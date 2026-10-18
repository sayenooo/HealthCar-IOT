"""Iteration 11: chronological walk-forward stability study on published REAL Tesla 3 trip.

Reuses real 2-second rounded means; NO fault labels or external validation.
Each fold has disjoint TEST windows. A fold may train on windows previously
used as TEST in an earlier fold: valid expanding-window retrospective backtest.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import IsolationForest
from healthcar.context_monitor import _candidate_models, operating_regimes, notification_policy
from healthcar.tesla_power import validate_frame, features


@dataclass(frozen=True)
class WalkForwardConfig:
    train_ends: tuple[int, ...] = (159, 199, 239, 279, 319, 359)
    tuning_count: int = 40
    calibration_count: int = 40
    test_count: int = 40
    threshold_quantile: float = 0.95
    seed: int = 2026


def define_folds(n: int, config: WalkForwardConfig) -> list[dict]:
    if (config.tuning_count < 20 or config.calibration_count < 20 or
        config.test_count < 20 or not .5 < config.threshold_quantile < 1 or
        not config.train_ends or any(t < 150 for t in config.train_ends)):
        raise ValueError('Invalid chronological study configuration')
    folds = []
    previous_test_end = -1
    for j, t in enumerate(config.train_ends, 1):
        b = t + config.tuning_count
        c = b + config.calibration_count
        d = c + config.test_count
        if d > n or c < previous_test_end or t <= (config.train_ends[j-2] if j>1 else -1):
            raise ValueError('Insufficient windows, overlapping test windows or invalid fold ordering')
        folds.append({'fold': j, 'train_end':t,'tune_end':b,'calibration_end':c,'test_end':d})
        previous_test_end = d
    return folds


def study(frame: pd.DataFrame, config: WalkForwardConfig = WalkForwardConfig()) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    df = validate_frame(frame).reset_index(drop=True)
    if not np.allclose(np.diff(df.time_s), 2.0, atol=1e-5, rtol=0):
        raise ValueError('This dataset must have contiguous 2-second windows')
    xs = features(df)
    y = df.battery_power_kw.to_numpy()
    regimes = operating_regimes(df)
    folds = define_folds(len(df), config)
    fold_records, observation_records = [], []
    for f in folds:
        a,b,c,d = f['train_end'],f['tune_end'],f['calibration_end'],f['test_end']
        candidates = _candidate_models(config.seed)
        tuned = []
        for name, mdl in candidates.items():
            mdl.fit(xs.iloc[:a],y[:a])
            tuned.append((float(mean_absolute_error(y[a:b],mdl.predict(xs.iloc[a:b]))), name, mdl))
        tuned.sort(key=lambda z:(z[0],z[1]))
        tune_mae,name,chosen = tuned[0]
        cal_prediction = chosen.predict(xs.iloc[b:c]); test_prediction = chosen.predict(xs.iloc[c:d])
        cal_residual = np.abs(y[b:c]-cal_prediction)
        test_residual = np.abs(y[c:d]-test_prediction)
        threshold = float(np.quantile(cal_residual,config.threshold_quantile))
        # The novelty model sees only kinematics, not contemporaneous measured battery power.
        forest=IsolationForest(n_estimators=120, random_state=config.seed, n_jobs=1,
                               contamination='auto')
        forest.fit(xs.iloc[:a])
        score_cal = -forest.score_samples(xs.iloc[b:c])
        score_test = -forest.score_samples(xs.iloc[c:d])
        novelty_thr=float(np.quantile(score_cal,config.threshold_quantile))
        residual_flag=test_residual>threshold
        context_flag=score_test>novelty_thr
        any_flag=residual_flag|context_flag
        notices=notification_policy(any_flag.tolist(),required=2,window=3,cooldown=5)
        persist_pred=y[c-1:d-1]
        median_pred=np.full(d-c, np.median(y[:a]))
        fold_records.append({
            **f,'selected_model':name,'tuning_mae_kw':tune_mae,
            'residual_calibration_q95_kw':threshold, 'novelty_calibration_q95':novelty_thr,
            'test_mae_kw':float(test_residual.mean()),'persistence_mae_kw':float(np.abs(y[c:d]-persist_pred).mean()),
            'train_median_mae_kw':float(np.abs(y[c:d]-median_pred).mean()),
            'review_windows':int(any_flag.sum()),'power_residual_flags':int(residual_flag.sum()),
            'unseen_context_flags':int(context_flag.sum()),'notifications':int(sum(notices)),
            'test_regime_stationary':int(sum(regimes[c:d]=='stationary')),
            'test_regime_decelerating':int(sum(regimes[c:d]=='decelerating')),
        })
        for off,k in enumerate(range(c,d)):
            observation_records.append({
                'fold':f['fold'], 'row_index':k,'time_s':float(df.time_s[k]),'regime':regimes[k],
                'actual_power_kw':float(y[k]), 'predicted_power_kw':float(test_prediction[off]),
                'absolute_error_kw':float(test_residual[off]),
                'persistence_abs_error_kw':float(abs(y[k]-persist_pred[off])),
                'residual_review':bool(residual_flag[off]),'context_review':bool(context_flag[off]),
                'research_review':bool(any_flag[off]),'notification':bool(notices[off]),
                'calibration_residual_threshold_kw':threshold,
            })
    table=pd.DataFrame(fold_records)
    obs=pd.DataFrame(observation_records)
    # Fold spread is not a population confidence interval; all points come from ONE trip.
    summary={
        'iteration':11, 'study_type':'expanding_window_walk_forward_backtest',
        'source':'Published real Tesla Model 3, 479 source-derived rounded 2-second means',
        'folds':len(table),'unique_test_windows':len(obs),
        'test_ranges':[[int(v['calibration_end']),int(v['test_end'])] for v in fold_records],
        'selected_models':{str(k):int(v) for k,v in table.selected_model.value_counts().items()},
        'pooled_oos_mae_kw':float(obs.absolute_error_kw.mean()),
        'pooled_persistence_mae_kw':float(obs.persistence_abs_error_kw.mean()),
        'per_fold_mae_min_kw':float(table.test_mae_kw.min()),
        'per_fold_mae_max_kw':float(table.test_mae_kw.max()),
        'pooled_review_windows':int(obs.research_review.sum()),
        'pooled_notifications':int(obs.notification.sum()),
        'review_windows_by_regime':{str(k):int(v) for k,v in obs[obs.research_review].regime.value_counts().items()},
        'fault_labels_available':False,'false_positive_rate':None,'failure_probability':None,
        'SCUT_multisensor_original_accessed':False,'real_same_EV_BMS_fusion':False,
        'important_limitation':('Not independent EV/trip generalization. Six sequential nonoverlapping test blocks '
                                'from the same trip with expanding training and only 40 calibration windows per fold. '
                                'Threshold exceedances are review burden, not fault detection. '
                                'Earlier test windows can become past training data in later folds.'),
    }
    return table,obs,summary
