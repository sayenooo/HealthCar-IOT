"""HealthCar Iteration 10: source-aware, multi-sensor, per-operating-mode screening.

Research only. A novelty flag is NOT a component fault, failure probability,
known false positive, or automotive safety alert. Modes are fitted separately.
Only earlier observations determine model parameters and calibration thresholds.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

REQUIRED = (
    'timestamp', 'vehicle_id', 'charging_signal', 'vehicle_speed_kmh', 'soc_pct',
    'pack_voltage_v', 'pack_current_a', 'pack_temp_min_c', 'pack_temp_max_c',
    'cell_voltage_delta_v',
)
MODES = {1: 'charging', 3: 'driving'}
FEATURES = (
    'vehicle_speed_kmh', 'soc_pct', 'pack_voltage_v', 'pack_current_a',
    'pack_temp_max_c', 'temperature_spread_c', 'cell_voltage_delta_v',
    'abs_pack_power_kw', 'voltage_change_per_min', 'current_change_per_min',
)

@dataclass(frozen=True)
class MultisensorConfig:
    train_frac: float = .60
    calibrate_frac: float = .20
    alert_quantile: float = .975
    min_train_valid: int = 80
    min_cal_valid: int = 25
    min_test_valid: int = 25
    max_step_s: float = 40.
    notifications_required: int = 2
    notifications_lookback: int = 3
    cooldown_s: float = 120.
    random_state: int = 2026


def validate_multisensor(frame: pd.DataFrame, *, max_step_s: float = 40.) -> pd.DataFrame:
    missing = set(REQUIRED) - set(frame.columns)
    if missing:
        raise ValueError(f'Missing genuine same-asset BMS channels: {sorted(missing)}')
    if not len(frame):
        raise ValueError('Empty telemetry')
    out = frame.copy()
    if out.vehicle_id.isna().any() or out.vehicle_id.nunique() != 1:
        raise ValueError('Only one explicitly identified physical vehicle is permitted')
    out['timestamp'] = pd.to_datetime(out.timestamp, utc=True, errors='coerce')
    if out.timestamp.isna().any():
        raise ValueError('Invalid timestamp')
    if out.timestamp.duplicated().any() or not out.timestamp.is_monotonic_increasing:
        raise ValueError('Timestamps must be unique and in chronological order')
    for k in REQUIRED:
        if k not in ('timestamp', 'vehicle_id'):
            out[k] = pd.to_numeric(out[k], errors='coerce')
    step = out.timestamp.diff().dt.total_seconds()
    # Quality rules check *data integrity*, not manufacturer-defined service limits.
    valid = (
        out.charging_signal.isin(MODES)
        & out.vehicle_speed_kmh.between(0, 254)
        & out.soc_pct.between(0, 100)
        & out.pack_voltage_v.between(1, 1000)
        & out.pack_current_a.between(-3000, 3000)
        & out.pack_temp_min_c.between(-40, 100)
        & out.pack_temp_max_c.between(-40, 100)
        & out.pack_temp_min_c.le(out.pack_temp_max_c)
        & out.cell_voltage_delta_v.between(0, 5)
    )
    for field in REQUIRED:
        if field not in ('timestamp', 'vehicle_id'):
            valid &= np.isfinite(out[field].to_numpy(dtype=float))
    out['mode'] = out.charging_signal.map(MODES).fillna('unknown')
    out['quality_status'] = np.where(valid, 'VALID', 'INVALID_OR_MISSING_CHANNEL')
    out['step_s'] = step
    out['temperature_spread_c'] = out.pack_temp_max_c-out.pack_temp_min_c
    out['abs_pack_power_kw'] = (out.pack_voltage_v*out.pack_current_a/1000).abs()
    continuity = (step.gt(0) & step.le(max_step_s)
                  & out.charging_signal.eq(out.charging_signal.shift())
                  & valid & valid.shift(fill_value=False))
    for k, new_name in [('pack_voltage_v','voltage_change_per_min'),
                        ('pack_current_a','current_change_per_min')]:
        out[new_name] = (out[k].diff()/step*60).where(continuity)
    return out


def _episodes(df: pd.DataFrame, *, max_gap_s: float) -> pd.DataFrame:
    """Group *chronologically adjacent* held-out flags; gaps split episodes."""
    columns = ['mode', 'start_utc', 'end_utc', 'observations', 'max_novelty_score']
    out,active = [],None
    for r in df.itertuples(index=False):
        if r.segment != 'test' or not r.review_flag or r.quality_status != 'VALID':
            if active is not None:
                out.append(active)
                active = None
            continue
        timestamp = pd.Timestamp(r.timestamp)
        if active is not None and (r.mode != active['mode'] or
                (timestamp-pd.Timestamp(active['end_utc'])).total_seconds()>max_gap_s):
            out.append(active)
            active = None
        if active is None:
            active = dict(mode=r.mode, start_utc=timestamp.isoformat(),
                          end_utc=timestamp.isoformat(), observations=0,
                          max_novelty_score=float('-inf'))
        active['end_utc'] = timestamp.isoformat()
        active['observations'] += 1
        active['max_novelty_score'] = max(active['max_novelty_score'], float(r.novelty_score))
    if active is not None:
        out.append(active)
    return pd.DataFrame(out, columns=columns)


def _notifications(test: pd.DataFrame, config: MultisensorConfig) -> pd.Series:
    """Causal 2-of-3 and cooldown. No future rows contribute to any notification."""
    notified = pd.Series(False, index=test.index)
    recent: list[bool] = []
    last = None
    previous_time = None
    previous_mode = None
    for idx, row in test.iterrows():
        time = row.timestamp
        if (previous_time is None or previous_mode != row['mode'] or
            (time-previous_time).total_seconds() > config.max_step_s):
            recent = []
        is_flag = bool(row.review_flag and row.quality_status=='VALID')
        recent.append(is_flag)
        recent = recent[-config.notifications_lookback:]
        allowed = last is None or (time-last).total_seconds() >= config.cooldown_s
        if is_flag and sum(recent) >= config.notifications_required and allowed:
            notified.at[idx] = True
            last = time
        previous_time, previous_mode = time, row['mode']
    return notified


def screen_multisensor(frame: pd.DataFrame, config: MultisensorConfig=MultisensorConfig()
                      ) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    if not (0.2 < config.train_frac < .8 and .1 <= config.calibrate_frac < .5 and
            config.train_frac + config.calibrate_frac < .9 and .5 < config.alert_quantile < 1):
        raise ValueError('Invalid chronological partition configuration')
    if (config.max_step_s <= 0 or config.notifications_required < 1 or
        config.notifications_lookback < config.notifications_required or config.cooldown_s < 0):
        raise ValueError('Invalid monitoring policy')
    out = validate_multisensor(frame, max_step_s=config.max_step_s).reset_index(drop=True)
    out['segment'] = 'unscored'
    out['novelty_score'] = np.nan
    out['mode_calibration_threshold'] = np.nan
    out['review_flag'] = False
    out['notification'] = False
    audits = {}
    for mode, g in out.groupby('mode', sort=True):
        if mode not in MODES.values():
            audits[mode] = {'status':'INVALID_OR_UNKNOWN_OPERATION', 'records':len(g)}
            continue
        # Partition boundaries depend on chronological *source rows*, not quality labels.
        ids = g.index.to_numpy()
        n = len(ids)
        cut1 = int(n*config.train_frac)
        cut2 = int(n*(config.train_frac+config.calibrate_frac))
        tr,ca,te = ids[:cut1],ids[cut1:cut2],ids[cut2:]
        out.loc[tr,'segment'] = 'train'
        out.loc[ca,'segment'] = 'calibration'
        out.loc[te,'segment'] = 'test'
        valid = out.quality_status.eq('VALID') & out[list(FEATURES)].notna().all(axis=1)
        tr = [i for i in tr if valid.at[i]]
        ca = [i for i in ca if valid.at[i]]
        te = [i for i in te if valid.at[i]]
        audit = {'status':'INSUFFICIENT_DATA', 'total_rows':n,
                 'quality_invalid':int((g.quality_status!='VALID').sum()),
                 'train_usable':len(tr),'calibration_usable':len(ca),'test_usable':len(te),
                 'heldout_fault_labels':False}
        if len(tr)<config.min_train_valid or len(ca)<config.min_cal_valid or len(te)<config.min_test_valid:
            audits[mode] = audit
            continue
        x = out[list(FEATURES)]
        scaler = RobustScaler().fit(x.loc[tr])
        model = IsolationForest(n_estimators=160, random_state=config.random_state,
                                contamination='auto', n_jobs=1)
        model.fit(scaler.transform(x.loc[tr]))
        # Calibration is performed on a strictly later segment than fitting.
        cal_scores = -model.score_samples(scaler.transform(x.loc[ca]))
        thr = float(np.quantile(cal_scores,config.alert_quantile))
        scores = -model.score_samples(scaler.transform(x.loc[te]))
        out.loc[te,'novelty_score'] = scores
        out.loc[te,'mode_calibration_threshold'] = thr
        flags = scores > thr
        out.loc[te,'review_flag'] = flags
        duration_s = max((out.at[te[-1],'timestamp']-out.at[te[0],'timestamp']).total_seconds(),0)
        audit.update({'status':'SCORED','threshold_from_calibration':thr,
                      'test_review_windows':int(flags.sum()),
                      'test_observed_hours':duration_s/3600,
                      'test_review_windows_per_hour':float(flags.sum()/(duration_s/3600)) if duration_s else None,
                      'real_fault_detection_precision':None,
                      'calibrated_failure_probability':None})
        audits[mode] = audit
    test = out[out.segment.eq('test')]
    out.loc[test.index,'notification'] = _notifications(test,config)
    episodes = _episodes(out, max_gap_s=config.max_step_s)
    report = {'iteration':10, 'research_protocol':'source-separated per-mode novelty calibration',
              'asset_id':str(out.vehicle_id.iloc[0]),
              'mode_audits':audits, 'review_episode_count':len(episodes),
              'notifications':int(out.notification.sum()),
              'same_asset_fusion':True,
              'fault_ground_truth_available':False,
              'failure_probability':None,
              'false_positive_rate':None,
              'data_source_attestation':'MUST_BE_SUPPLIED_BY_CALLER',
              'limitations':[
                  'No labeled failures: flags measure review burden, NOT false-positive rate.',
                  'Models trained separately for driving and charging. No cross-asset merging.',
                  'Calibration quantiles may drift. Not validated as safety thresholds.',
                  'Sparse or poor quality modes remain unscored; no fabricated predictions.',
              ]}
    return out, episodes, report
