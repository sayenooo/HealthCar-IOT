"""Chronology-preserving, per-vehicle anomaly screening on TUM UDS time slots.

This is *unsupervised novelty screening*. Neither an anomaly nor the numerical
score means an EV component failure, a failure risk, or a safety diagnosis.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

CORE = ('vehicle_speed_kmh', 'soc_pct', 'pack_voltage_v')
OPTIONAL = ('pack_temp_min_c', 'pack_temp_max_c', 'cell_voltage_delta_v')
NUMERIC = CORE + OPTIONAL

@dataclass(frozen=True)
class FieldConfig:
    train_fraction: float = 0.60
    alert_quantile: float = 0.975
    minimum_train: int = 100
    maximum_gap_seconds: float = 40.0
    random_seed: int = 2026


def build_field_features(frame: pd.DataFrame, maximum_gap_seconds: float = 40.) -> pd.DataFrame:
    missing = {'timestamp','vehicle_id', *CORE}.difference(frame.columns)
    if missing:
        raise ValueError(f'Field input missing: {sorted(missing)}')
    df = frame.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce', utc=True)
    if df['timestamp'].isna().any():
        raise ValueError('Invalid telemetry timestamps')
    if df[['timestamp','vehicle_id']].duplicated().any():
        raise ValueError('Duplicate (vehicle_id, timestamp) pairs')
    df = df.sort_values(['vehicle_id', 'timestamp']).reset_index(drop=True)
    for c in NUMERIC:
        if c not in df:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors='coerce')
        df.loc[~np.isfinite(df[c]), c] = np.nan
    # Ranges are *data integrity checks*, NOT automotive engineering fault thresholds.
    valid = (df['soc_pct'].between(0,100) &
             df['vehicle_speed_kmh'].between(0,254) &
             df['pack_voltage_v'].between(0,1000))
    for c,lo,hi in [('pack_temp_min_c',-40,100),('pack_temp_max_c',-40,100),
                    ('cell_voltage_delta_v',0,5)]:
        valid &= df[c].isna() | df[c].between(lo,hi)
    temp_order_ok = (df['pack_temp_min_c'].isna() | df['pack_temp_max_c'].isna() |
                     df['pack_temp_min_c'].le(df['pack_temp_max_c']))
    valid &= temp_order_ok
    missing_core = df[list(CORE)].isna().any(axis=1)
    df['quality_status'] = np.select(
        [missing_core,~valid],['MISSING_CORE','INVALID_RANGE'],default='VALID'
    )
    df['temp_spread_c'] = df['pack_temp_max_c'] - df['pack_temp_min_c']
    by_vehicle = df.groupby('vehicle_id', sort=False)
    seconds = by_vehicle['timestamp'].diff().dt.total_seconds()
    df['sensor_gap_s'] = seconds
    good_adjacent = seconds.gt(0) & seconds.le(maximum_gap_seconds)
    for name in ['vehicle_speed_kmh','pack_voltage_v','soc_pct','pack_temp_max_c']:
        delta = by_vehicle[name].diff()
        prev_valid = by_vehicle['quality_status'].shift().eq('VALID')
        df[f'{name}_change_per_min'] = ((delta / seconds) * 60).where(good_adjacent & prev_valid & df.quality_status.eq('VALID'))
    return df


def score_field_anomalies(frame: pd.DataFrame, config: FieldConfig = FieldConfig()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit independently per vehicle on chronological prefix, score subsequent rows.

    Threshold is estimated from training scores only. Anomaly-rate on field
    data is NOT a precision/recall or validated failure detection metric.
    """
    if not 0 < config.train_fraction < 1 or not 0 < config.alert_quantile < 1:
        raise ValueError('Training fraction / score quantile must lie in (0,1)')
    df = build_field_features(frame, maximum_gap_seconds=config.maximum_gap_seconds)
    df['segment'] = 'not_scored'
    df['anomaly_score'] = np.nan
    df['anomaly_threshold'] = np.nan
    df['anomaly_flag'] = False
    df['flag_ml'] = False
    df['flag_robust_change'] = False
    df['robust_change_score'] = np.nan
    df['review_reason'] = np.where(df.quality_status.eq('VALID'), 'NO_EVIDENCE', 'DATA_QUALITY_REVIEW')
    metrics = []
    for vid, g in df.groupby('vehicle_id', sort=True):
        good = g[g.quality_status.eq('VALID')]
        n_valid = len(good)
        n_train = int(np.floor(n_valid * config.train_fraction))
        entry = {'vehicle_id':vid,'total_slots':int(len(g)),
                 'valid_slots':int(n_valid), 'invalid_slots':int(len(g)-n_valid),
                 'train_slots':int(n_train), 'heldout_slots':int(n_valid-n_train),
                 'train_cutoff_utc':None,'train_flagged':0,'heldout_flagged':0,
                 'heldout_alert_rate':np.nan,'threshold':np.nan,
                 'status':'INSUFFICIENT_TRAINING_DATA'}
        if n_train < config.minimum_train or n_valid - n_train < 10:
            metrics.append(entry)
            continue
        train_idx = good.index[:n_train]
        held_idx = good.index[n_train:]
        cutoff = df.loc[train_idx[-1],'timestamp']
        # Candidate features must be available frequently in the TRAIN prefix.
        # Level features drift naturally as SOC depletes and driving regimes change;
        # fit on step-rates and within-pack spreads instead. Absolute limits
        # remain in the separate quality audit, not the novelty model.
        candidates = ['cell_voltage_delta_v','temp_spread_c',
                      'vehicle_speed_kmh_change_per_min',
                      'pack_voltage_v_change_per_min','soc_pct_change_per_min',
                      'pack_temp_max_c_change_per_min']
        selected = [c for c in candidates if df.loc[train_idx, c].notna().mean() >= .85
                    and df.loc[train_idx,c].nunique(dropna=True) > 1]
        if len(selected)<2:
            entry['status'] = 'INSUFFICIENT_INFORMATIVE_FEATURES'
            metrics.append(entry)
            continue
        # Strict complete-case scoring; no fitted median from future data.
        train_good = df.loc[train_idx,selected].notna().all(axis=1)
        held_good = df.loc[held_idx,selected].notna().all(axis=1)
        tr_idx = train_idx[train_good.to_numpy()]
        te_idx = held_idx[held_good.to_numpy()]
        entry.update({'train_usable':int(len(tr_idx)),'heldout_usable':int(len(te_idx)),
                      'features':';'.join(selected),'train_cutoff_utc':cutoff.isoformat()})
        if len(tr_idx) < config.minimum_train or len(te_idx) < 10:
            entry['status'] = 'INSUFFICIENT_COMPLETE_SLOTS'
            metrics.append(entry)
            continue
        model = IsolationForest(n_estimators=200, max_samples='auto',
                                contamination='auto', random_state=config.random_seed)
        model.fit(df.loc[tr_idx,selected])
        train_scores = -model.score_samples(df.loc[tr_idx,selected])
        hold_scores = -model.score_samples(df.loc[te_idx,selected])
        threshold = float(np.quantile(train_scores,config.alert_quantile))
        # Complement IF with a train-calibrated robust single-sensor change
        # detector. A large instantaneous physical change may be lost in IF's
        # joint multidimensional score. No future observations tune the scales.
        ratecols = [c for c in selected if c.endswith('_change_per_min')]
        robust_train = np.zeros(len(tr_idx),dtype=float)
        robust_held = np.zeros(len(te_idx),dtype=float)
        if ratecols:
            tr = df.loc[tr_idx,ratecols].to_numpy(dtype=float)
            te = df.loc[te_idx,ratecols].to_numpy(dtype=float)
            center = np.median(tr,axis=0)
            mad = 1.4826 * np.median(np.abs(tr-center),axis=0)
            q05, q95 = np.quantile(tr,[.05,.95],axis=0)
            scale = np.maximum.reduce([mad,(q95-q05)/3.29, np.full_like(mad,1e-3)])
            robust_train = np.max(np.abs((tr-center)/scale),axis=1)
            robust_held = np.max(np.abs((te-center)/scale),axis=1)
        # 6 robust standard deviations OR empirical extreme tail on training.
        robust_threshold = max(6.0,float(np.quantile(robust_train,.995)))
        ml_train_flags = train_scores > threshold
        ml_held_flags = hold_scores > threshold
        robust_train_flags = robust_train > robust_threshold
        robust_held_flags = robust_held > robust_threshold
        combined_train = ml_train_flags | robust_train_flags
        combined_held = ml_held_flags | robust_held_flags
        df.loc[tr_idx,'segment'] = 'train'
        df.loc[te_idx,'segment'] = 'heldout'
        df.loc[tr_idx,'anomaly_score'] = train_scores
        df.loc[te_idx,'anomaly_score'] = hold_scores
        df.loc[tr_idx,'anomaly_threshold'] = threshold
        df.loc[te_idx,'anomaly_threshold'] = threshold
        df.loc[tr_idx,'flag_ml'] = ml_train_flags
        df.loc[te_idx,'flag_ml'] = ml_held_flags
        df.loc[tr_idx,'flag_robust_change'] = robust_train_flags
        df.loc[te_idx,'flag_robust_change'] = robust_held_flags
        df.loc[tr_idx,'robust_change_score'] = robust_train
        df.loc[te_idx,'robust_change_score'] = robust_held
        df.loc[tr_idx,'anomaly_flag'] = combined_train
        df.loc[te_idx,'anomaly_flag'] = combined_held
        flagged = df.loc[te_idx,'anomaly_flag']
        df.loc[te_idx[flagged.to_numpy()], 'review_reason'] = 'UNUSUAL_SENSOR_PATTERN'
        entry.update({'status':'SCORED','train_usable':int(len(tr_idx)),
                      'heldout_usable':int(len(te_idx)),
                      'train_flagged':int(combined_train.sum()),
                      'heldout_flagged':int(flagged.sum()),
                      'heldout_ml_flagged':int(ml_held_flags.sum()),
                      'heldout_change_flagged':int(robust_held_flags.sum()),
                      'robust_change_threshold':robust_threshold,
                      'heldout_alert_rate':float(flagged.mean()),'threshold':threshold})
        metrics.append(entry)
    df['requires_review'] = df.quality_status.ne('VALID') | (df.anomaly_flag & df.segment.eq('heldout'))
    return df, pd.DataFrame(metrics)


def make_test_fixture(n=720, seed=2026) -> pd.DataFrame:
    """Clearly SYNTHETIC UDS-shaped data to test time-alignment and scorer."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    speed = np.clip(38 + 20*np.sin(t/21) + rng.normal(0,3,n), 0, 108)
    soc = 92 - t*.045 + .8*np.sin(t/55)
    volt = 370 + .65*soc - .18*speed + rng.normal(0,.9,n)
    tempmin = 19 + 3*np.sin(t/90) + .015*speed
    tempmax = tempmin + 1 + .5*np.sin(t/24)
    cell_delta = .015 + np.maximum(0,speed) * .00005
    inject = np.zeros(n,dtype=bool)
    for k in [int(n*.72),int(n*.83),int(n*.92)]:
        volt[k] -= 85
        inject[k] = True
    return pd.DataFrame({'timestamp':pd.date_range('2024-05-01',periods=n,freq='10s',tz='UTC'),
                         'vehicle_id':'SYNTHETIC_FIXTURE', 'vehicle_speed_kmh':speed,
                         'soc_pct':soc,'pack_voltage_v':volt,
                         'pack_temp_min_c':tempmin,'pack_temp_max_c':tempmax,
                         'cell_voltage_delta_v':cell_delta,'injected_synthetic_spike':inject})
