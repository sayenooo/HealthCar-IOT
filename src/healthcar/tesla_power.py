"""Research-only power expectation and novelty screening for Tesla EV-PINO telemetry.

This detects unusual driving POWER patterns, not mechanical faults or failure risk.
Data are sequential observations; no future data are used for prediction or calibration.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor, IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error

FEATURE_COLUMNS = ('speed_mps','acceleration_mps2','speed_squared','tractive_proxy','brake_proxy')
SCALING = (100, 10, 100)
BASE36 = '0123456789abcdefghijklmnopqrstuvwxyz'
SOURCE_URL = 'https://github.com/SUNY-MEC-MEIC-Lab/EV-PINO/blob/main/Tesla3data/Tesla3_full.csv'
SOURCE_SHA = 'aa0fd6c50310909a8aeb764f09489fd58da4aa65'
CHECKSUMS = (90345812, 40817265, -99934)


def decode_offline_derived(path: str | Path) -> pd.DataFrame:
    """Decode verified 2-second mean data derived from source CSV.

    The original 9,574 rows are not bundled. Values are quantized to: mean speed
    0.01 m/s, mean battery power 10 W, mean acceleration 0.01 m/s².
    These are non-overlapping window averages, NOT the original source samples.
    """
    text = Path(path).read_text(encoding='utf-8').strip()
    parts = text.split('/')
    if len(parts) != 479:
        raise ValueError(f'Expected 479 2-second windows, got {len(parts)}')
    running=[0,0,0]
    records=[]
    for row in parts:
        fields=row.split('.')
        if len(fields)!=3:
            raise ValueError('Corrupted packed window')
        for j,token in enumerate(fields):
            sign=-1 if token.startswith('~') else 1
            running[j]+=sign*int(token.lstrip('~'),36)
        records.append(tuple(running))
    weighted=tuple(sum((i+1)*record[j] for i,record in enumerate(records)) for j in range(3))
    if weighted!=CHECKSUMS:
        raise ValueError(f'Derived data integrity mismatch: {weighted}')
    frame=pd.DataFrame(records,columns=['speed_q','power_q','accel_q'])
    frame['time_s']=np.arange(len(frame))*2.0
    frame['speed_mps']=frame.speed_q / 100.0
    frame['battery_power_kw']=frame.power_q / 100.0 # power_q=watts/10, => kW = q /100
    frame['acceleration_mps2']=frame.accel_q / 100.0
    return frame[['time_s','speed_mps','acceleration_mps2','battery_power_kw']]


def aggregate_original_csv(path: str | Path) -> pd.DataFrame:
    """Use original real CSV when externally downloaded. No synthetic defaults.

    Sanity checks avoid interpreting original m/s as km/h or kW as watts.
    """
    raw=pd.read_csv(path)
    required={'Time','Speed','BatteryPower','Acceleration'}
    if not required.issubset(raw):
        raise ValueError(f'Original EV-PINO CSV missing: {sorted(required-set(raw.columns))}')
    vals=raw[['Time','Speed','BatteryPower','Acceleration']].copy()
    for key in vals:
        vals[key]=pd.to_numeric(vals[key],errors='coerce')
    if vals.isna().any().any():
        raise ValueError('Invalid or missing numbers in original source')
    if vals.Time.duplicated().any() or not vals.Time.is_monotonic_increasing:
        raise ValueError('Source time not strictly increasing')
    if not np.allclose(vals.Time.to_numpy()[:100],np.arange(100)*0.1,atol=1e-5):
        raise ValueError('Unexpected sampling interval')
    vals['window']=np.floor(vals.Time/2).astype(int)
    grouped=vals.groupby('window',sort=True)[['Speed','BatteryPower','Acceleration']].mean()
    if len(grouped)<200:
        raise ValueError('Insufficient field-data windows')
    frame=pd.DataFrame({
        'time_s':grouped.index.to_numpy(dtype=float)*2,
        'speed_mps':grouped.Speed.to_numpy(),
        'acceleration_mps2':grouped.Acceleration.to_numpy(),
        'battery_power_kw':grouped.BatteryPower.to_numpy()/1000,
    })
    return frame


def validate_frame(frame: pd.DataFrame) -> pd.DataFrame:
    needed={'time_s','speed_mps','acceleration_mps2','battery_power_kw'}
    if not needed.issubset(frame.columns):
        raise ValueError('Missing Tesla field columns')
    df=frame.copy()
    for k in needed:
        df[k]=pd.to_numeric(df[k],errors='coerce')
    if df[list(needed)].isna().any().any() or not np.isfinite(df[list(needed)]).all().all():
        raise ValueError('Non-finite telemetry')
    if len(df)<250 or df.time_s.duplicated().any() or not df.time_s.is_monotonic_increasing:
        raise ValueError('At least 250 strictly chronological time windows required')
    # Signal sanity checks, NOT predictive health thresholds.
    if df.battery_power_kw.abs().max()>500 or df.speed_mps.abs().max()>120 or df.acceleration_mps2.abs().max()>20:
        raise ValueError('Unreasonable physical units; verify source')
    return df


def features(frame: pd.DataFrame) -> pd.DataFrame:
    df=validate_frame(frame)
    speed=df.speed_mps.clip(lower=0)
    a=df.acceleration_mps2
    return pd.DataFrame({
        'speed_mps':speed,
        'acceleration_mps2':a,
        'speed_squared':speed**2,
        'tractive_proxy':speed*a.clip(lower=0),
        'brake_proxy':speed*(-a).clip(lower=0),
    },index=frame.index)


@dataclass(frozen=True)
class TeslaConfig:
    train_fraction: float=.60
    validation_fraction: float=.20
    alert_quantile: float=.975
    random_seed: int=2026


def run_power_experiment(frame: pd.DataFrame, config: TeslaConfig=TeslaConfig()) -> tuple[pd.DataFrame,pd.DataFrame,dict]:
    """Select predictive models using validation; evaluate on held-out TEST.

    Residual threshold set on unrefitted VAL residuals after model selection;
    since selection uses VAL, threshold is exploratory not independently calibrated.
    Train-only Isolation Forest threshold is 97.5% train-score quantile.
    """
    df=validate_frame(frame).reset_index(drop=True)
    X=features(df)
    y=df.battery_power_kw.to_numpy()
    n=len(df);tr=int(n*config.train_fraction);va=int(n*(config.train_fraction+config.validation_fraction))
    if tr<150 or va-tr<40 or n-va<40 or not 0<config.alert_quantile<1:
        raise ValueError('Not enough chronological train/validation/test windows')
    base=dict(
        Ridge=make_pipeline(StandardScaler(),Ridge(alpha=25)),
        RandomForest=RandomForestRegressor(n_estimators=180,min_samples_leaf=4,max_features=.9,random_state=config.random_seed,n_jobs=1),
        HistGradientBoosting=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,min_samples_leaf=12,l2_regularization=10,random_state=config.random_seed),
    )
    preds={}
    metrics=[]
    def push(model,ypv,ypt):
        for name,idx,p in [('validation',slice(tr,va),ypv),('test',slice(va,n),ypt)]:
            metrics.append({'model':model,'segment':name,'n':len(y[idx]),'mae_kw':mean_absolute_error(y[idx],p),
                            'rmse_kw':np.sqrt(mean_squared_error(y[idx],p))})
    val_median=np.full(va-tr,np.median(y[:tr]));test_median=np.full(n-va,np.median(y[:tr]))
    push('TrainMedian',val_median,test_median)
    push('Persistence',y[tr-1:va-1],y[va-1:n-1])
    for key,model in base.items():
        model.fit(X.iloc[:tr],y[:tr])
        p_val=model.predict(X.iloc[tr:va]);p_test=model.predict(X.iloc[va:n])
        push(key,p_val,p_test)
        preds[key]=(p_val,p_test,model)
    table=pd.DataFrame(metrics)
    selection=table[(table.segment=='validation') & table.model.isin(base)].sort_values(['mae_kw','model']).iloc[0]
    best_name=str(selection.model)
    p_val,p_test,chosen=preds[best_name]
    residual_val=np.abs(y[tr:va]-p_val)
    residual_test=np.abs(y[va:]-p_test)
    resid_thresh=float(np.quantile(residual_val,config.alert_quantile))
    # The novelty baseline is calibrated on train only. No test labels exist.
    forest=IsolationForest(n_estimators=200,random_state=config.random_seed,contamination='auto')
    novelty_cols=['speed_mps','acceleration_mps2','battery_power_kw']
    v=df[novelty_cols].to_numpy()
    forest.fit(v[:tr])
    train_nov=-forest.score_samples(v[:tr])
    all_nov=-forest.score_samples(v)
    novelty_thr=float(np.quantile(train_nov,config.alert_quantile))
    scored=df.copy()
    scored['segment']=np.where(scored.index<tr,'train',np.where(scored.index<va,'validation','test'))
    scored['predicted_power_kw']=np.nan
    scored.loc[tr:va-1,'predicted_power_kw']=p_val
    scored.loc[va:,'predicted_power_kw']=p_test
    scored['abs_residual_kw']=(scored.battery_power_kw-scored.predicted_power_kw).abs()
    scored['anomaly_novelty_score']=all_nov
    scored['flag_ml_novelty']=all_nov>novelty_thr
    scored['flag_unexpected_power']=(scored.abs_residual_kw>resid_thresh).fillna(False)
    scored['flag_review']=(scored.flag_ml_novelty|scored.flag_unexpected_power)&scored.segment.eq('test')
    scored['review_note']=np.where(scored.flag_review,'UNUSUAL_DRIVING_POWER_PATTERN — NOT CONFIRMED FAILURE','NO_RESEARCH_ALERT')
    test=scored[scored.segment=='test']
    report={
        'data_type':'REAL published Tesla Model 3 driving data; 2-second derived, rounded window means',
        'original_row_count':9574,'window_count':n,'train_windows':tr,'validation_windows':va-tr,'test_windows':n-va,
        'source_url':SOURCE_URL,'source_git_blob_sha':SOURCE_SHA,
        'selected_model':best_name,'selection_criterion':'minimum validation MAE among ML candidates',
        'best_ml_validation_mae_kw':float(selection.mae_kw),
        'best_ml_test_mae_kw':float(table[(table.model==best_name)&(table.segment=='test')].mae_kw.iloc[0]),
        'persistence_test_mae_kw':float(table[(table.model=='Persistence')&(table.segment=='test')].mae_kw.iloc[0]),
        'residual_validation_threshold_kw':resid_thresh,'novelty_train_threshold':novelty_thr,
        'test_review_windows':int(test.flag_review.sum()),
        'test_review_rate':float(test.flag_review.mean()),
        'test_novelty_windows':int(test.flag_ml_novelty.sum()),
        'test_unexpected_power_windows':int(test.flag_unexpected_power.sum()),
        'failure_labels_available':False,
        'precision_recall_estimated':False,
        'limitations':['No verified vehicle fault labels or failure probabilities.',
                       'Only one trip from one car; train/test phases differ in driving regimes.',
                       'Dataset lacks temperature, cell balance, pack voltage, SOC, and current.',
                       'Power model uses contemporaneously observed speed/acceleration to assess unexpected load; it is not long-term RUL forecasting.',
                       'Validation reused for model selection and residual threshold; alerts exploratory.',
                       'Source speed and acceleration interpreted as SI units; verify publisher documentation for complete units.'],
    }
    return scored,table,report
