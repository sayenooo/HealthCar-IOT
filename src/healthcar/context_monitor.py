"""Iteration 8: leakage-controlled, context-aware research screening for one real EV trip.

Scope: within-trip Tesla Model 3 measured speed, acceleration and power only.
No battery degradation, cell voltage, temperature or certified failure information.
Calibrated *exploratory* alert thresholds cannot guarantee nominal coverage during drift.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor, IsolationForest
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error
from healthcar.tesla_power import features,validate_frame,SOURCE_URL,SOURCE_SHA


@dataclass(frozen=True)
class ContextConfig:
    train_end: int = 239
    tune_end: int = 311
    calibration_end: int = 383
    residual_quantile: float = 0.95
    novelty_quantile: float = 0.95
    min_regime_cal_rows: int = 20
    required_recent_flags: int = 2
    recent_window_count: int = 3
    alert_cooldown_windows: int = 5
    random_state: int = 2026


def operating_regimes(frame:pd.DataFrame)->np.ndarray:
    """Current observable context only; no target, future, labels or inferred SOH."""
    speed=frame['speed_mps'].to_numpy(dtype=float)
    accel=frame['acceleration_mps2'].to_numpy(dtype=float)
    return np.select([speed<=.5,accel>=.3,accel<=-.3],
                     ['stationary','accelerating','decelerating'],default='steady').astype(str)


def notification_policy(raw_flags:list[bool] | np.ndarray, *, required:int=2, window:int=3, cooldown:int=5)->list[bool]:
    """Causal notification decisions: current/past flags only, no future or backdating."""
    if not (1<=required<=window and cooldown>=1):
        raise ValueError('Invalid notification policy')
    if any(not isinstance(v,(bool,np.bool_)) for v in raw_flags):
        raise ValueError('Notifications accept only genuine booleans')
    result=[];last=-cooldown
    for i,value in enumerate(raw_flags):
        recent=raw_flags[max(0,i-window+1):i+1]
        notify=bool(value and sum(recent)>=required and i-last>=cooldown)
        result.append(notify)
        if notify:last=i
    return result


def _candidate_models(seed:int)->dict:
    return {
       'Ridge':make_pipeline(StandardScaler(),Ridge(alpha=25)),
       'RandomForest':RandomForestRegressor(n_estimators=180,min_samples_leaf=4,max_features=.9,random_state=seed,n_jobs=1),
       'HistGradientBoosting':HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,min_samples_leaf=12,l2_regularization=10,random_state=seed),
    }


def run_context_monitor(frame:pd.DataFrame, config:ContextConfig=ContextConfig())->tuple[pd.DataFrame,pd.DataFrame,dict[str,Any]]:
    """Fit->tune->calibrate->locked test. Context bins rely solely on observed kinematics.

    Held-out test is never used for hyperparameter/model selection or threshold setting.
    Counts measure review burden, NOT false positive rates without fault labels.
    """
    df=validate_frame(frame).reset_index(drop=True)
    n=len(df)
    a,b,c=config.train_end,config.tune_end,config.calibration_end
    if not (150<=a<b<c<n and min(b-a,c-b,n-c)>=40):
        raise ValueError('Training/tuning/calibration/test partitions too small or overlapping')
    if not (0<config.residual_quantile<1 and 0<config.novelty_quantile<1 and config.min_regime_cal_rows>0):
        raise ValueError('Invalid calibration configuration')
    if not np.allclose(np.diff(df.time_s.to_numpy()),2.0,rtol=0,atol=1e-5):
        raise ValueError('A contiguous 2-second real driving time series is required')
    x=features(df);y=df.battery_power_kw.to_numpy(dtype=float)
    selected=[];model_map=_candidate_models(config.random_state)
    for name,model in model_map.items():
        model.fit(x.iloc[:a],y[:a])
        tune_err=float(mean_absolute_error(y[a:b],model.predict(x.iloc[a:b])))
        selected.append({'model':name,'tune_n':b-a,'tune_mae_kw':tune_err})
    table=pd.DataFrame(selected).sort_values(['tune_mae_kw','model']).reset_index(drop=True)
    best=str(table.iloc[0].model);model=model_map[best]
    reg=operating_regimes(df)
    expected=np.full(n,np.nan)
    expected[a:]=model.predict(x.iloc[a:])
    residual=np.abs(y-expected)
    cal=residual[b:c]
    global_thr=float(np.quantile(cal,config.residual_quantile))
    thresholds={};counts={}
    for name in sorted(set(reg)):
        local=cal[reg[b:c]==name]
        counts[name]=int(len(local))
        thresholds[name]=float(np.quantile(local,config.residual_quantile)) if len(local)>=config.min_regime_cal_rows else global_thr
    # Novel operating context is separately evaluated without contemporaneous battery power.
    novelty_inputs=x[['speed_mps','acceleration_mps2','speed_squared','tractive_proxy','brake_proxy']].to_numpy()
    forest=IsolationForest(n_estimators=200,contamination='auto',random_state=config.random_state,n_jobs=1)
    forest.fit(novelty_inputs[:a])
    novelty=-forest.score_samples(novelty_inputs)
    novelty_threshold=float(np.quantile(novelty[b:c],config.novelty_quantile))
    contextual_threshold=np.array([thresholds[r] for r in reg])
    res_flag=np.zeros(n,dtype=bool);nov_flag=np.zeros(n,dtype=bool)
    res_flag[c:]=residual[c:]>contextual_threshold[c:]
    nov_flag[c:]=novelty[c:]>novelty_threshold
    raw=res_flag|nov_flag
    notifications=np.zeros(n,dtype=bool)
    notifications[c:]=notification_policy(raw[c:].tolist(),required=config.required_recent_flags,
                                           window=config.recent_window_count,cooldown=config.alert_cooldown_windows)
    seg=np.select([df.index<a,df.index<b,df.index<c],['train','tuning','calibration'],default='test')
    scored=df.copy()
    scored['segment']=seg
    scored['regime']=reg
    scored['model_expected_power_kw']=expected
    scored['absolute_residual_kw']=residual
    scored['context_threshold_kw']=contextual_threshold
    scored['novelty_score']=novelty
    scored['flag_power_residual']=res_flag
    scored['flag_novel_context']=nov_flag
    scored['flag_research_review']=raw
    scored['notification_issued']=notifications
    scored['alert_explanation']=np.select([res_flag&nov_flag,res_flag,nov_flag],
        ['POWER_MISMATCH_AND_UNSEEN_DRIVING_CONTEXT','POWER_DEVIATES_FROM_CONTEXT_EXPECTATION','OPERATING_CONTEXT_DIFFERS_FROM_CALIBRATION'],
        default='NO_REVIEW_ALERT')
    held=scored.iloc[c:].copy()
    context_stats=[]
    for name in sorted(set(reg)):
        block=held[held.regime==name]
        context_stats.append({'regime':name,'calibration_n':counts[name],
            'train_n':int(sum(reg[:a]==name)),'test_n':len(block),
            'test_mae_kw':round(float(block.absolute_residual_kw.mean()),6) if len(block) else None,
            'test_review_count':int(block.flag_research_review.sum()),
            'test_notifications':int(block.notification_issued.sum()),
            'fallback_to_global_threshold':counts[name]<config.min_regime_cal_rows})
    horizon_s=float(n-c)*2
    report={
       'iteration':8,'project':'HealthCar','study_type':'one_vehicle_context_aware_power_anomaly_screen',
       'source_url':SOURCE_URL,'source_git_blob_sha':SOURCE_SHA,
       'real_source_derived_windows':n,'source_original_row_count':9574,
       'source_precision':'2-second rounded means (speed 0.01 m/s, acceleration 0.01 m/s2, power 0.01 kW)',
       'partition_windows':{'train':a,'tune':b-a,'calibration':c-b,'test':n-c},
       'selected_model':best,'model_chosen_using':'tuning MAE exclusively',
       'threshold_chosen_using':'separate later calibration partition exclusively',
       'test_power_mae_kw':round(float(held.absolute_residual_kw.mean()),6),
       'calibration_global_residual_p95_kw':round(global_thr,6),
       'context_residual_threshold_kw':{name:round(t,6) for name,t in thresholds.items()},
       'context_calibration_count':counts,
       'novelty_calibration_threshold':round(novelty_threshold,6),
       'test_review_windows':int(held.flag_research_review.sum()),
       'test_residual_flag_windows':int(held.flag_power_residual.sum()),
       'test_novelty_flag_windows':int(held.flag_novel_context.sum()),
       'test_notifications':int(held.notification_issued.sum()),
       'test_minutes':horizon_s/60,
       'test_review_rate':round(float(held.flag_research_review.mean()),6),
       'context_breakdown':context_stats,
       'fault_ground_truth_available':False,'fault_probability':None,'false_positive_rate_available':False,
       'soh_estimate_available':False,'pack_current_voltage_soc_temperature_available':False,
       'causal_notifications':True,
       'limitations':[
           'Recorded power and kinematics from one short Tesla trip; NOT battery BMS telemetry.',
           'No verified failure labels: count and rate are review burdens, not false positives or diagnostics.',
           'A 95th percentile from 72 chronological calibration windows has NO guaranteed future coverage under drift.',
           'Rare contexts use a pooled calibration threshold, which may be inappropriate for those regimes.',
           'Already-existing study/test partition has been revisited across iterations: exploratory retrospective analysis, not independent external validation.',
           'Notification persistence/cooldown reduce alerts but may miss short critical events; not validated for safety use.',
       ],
       'owner_recommendation':'Research-only review of unexpected trip power; check driving context. Not evidence of a vehicle fault. Do not make safety decisions from this experiment.',
    }
    return scored,table,report
