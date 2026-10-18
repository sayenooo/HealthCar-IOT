"""Iteration 14: lab SOH forecasting, calibration and honest uncertainty reporting.

All four cells are NASA-derived laboratory discharge records, NOT in-vehicle telemetry.
Chronological target-time split: train 50%, tune 15%, calibrate 15%, test 20%.
The calibration step NEVER sees the final test targets. Rolling-origin forecasts observe
real SOH at origin t, rather than recursively using earlier model predictions.

Split-conformal quantile is used as an empirical interval. The classical coverage
*guarantee does not apply* to serially dependent, changing battery degradation series.
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
import pandas as pd
from .forecasting import FEATURES, load_cells, make_samples, models

PARTITIONS = ('train', 'tune', 'calibrate', 'test')
MODEL_NAMES = ('persistence', 'ridge', 'random_forest')


def chronological_partition(samples: pd.DataFrame, cells: pd.DataFrame) -> pd.DataFrame:
    """Tag samples by their *target* time within each asset, not row order.

    The label for any training example precedes every tune/calibration/test label
    from the same cell. Horizons are paired with features observable at origin.
    """
    out = samples.copy()
    if not len(out):
        raise ValueError('No rows for partitioning')
    out['evaluation_split'] = ''
    max_n = cells.groupby('battery_id')['discharge_index'].max().to_dict()
    for ident, idx in out.groupby('battery_id').groups.items():
        n = int(max_n[ident])
        t = out.loc[idx, 'target_cycle'].to_numpy(dtype=float)
        if not np.all(np.isfinite(t)):
            raise ValueError('Nonfinite target cycle')
        thresholds = (math.floor(.50*n), math.floor(.65*n), math.floor(.80*n))
        if not (thresholds[0] < thresholds[1] < thresholds[2]):
            raise ValueError(f'Insufficient cycles to partition {ident}')
        out.loc[idx, 'evaluation_split'] = np.select(
            [t <= thresholds[0], t <= thresholds[1], t <= thresholds[2]],
            ['train', 'tune', 'calibrate'], default='test'
        )
    for ident, g in out.groupby('battery_id'):
        for a, b in zip(PARTITIONS, PARTITIONS[1:]):
            left=g.loc[g.evaluation_split.eq(a),'target_cycle']
            right=g.loc[g.evaluation_split.eq(b),'target_cycle']
            if left.empty or right.empty or left.max() >= right.min():
                raise ValueError(f'Empty/overlapping split for {ident}: {a}/{b}')
    return out


def conformal_radius(abs_residuals, alpha: float = .10) -> float:
    """Finite-sample ranked absolute residual radius; no symmetric np.quantile ambiguity."""
    if not 0 < alpha < 1:
        raise ValueError('alpha must be in (0,1)')
    residuals = np.asarray(abs_residuals, dtype=float)
    if residuals.ndim != 1 or not len(residuals) or not np.isfinite(residuals).all() or (residuals < 0).any():
        raise ValueError('Expected nonempty finite nonnegative residual vector')
    k = int(math.ceil((len(residuals) + 1) * (1 - alpha)))
    if k > len(residuals):
        return float('inf')  # Not enough independent-like calibration observations for this quantile
    return float(np.sort(residuals)[k-1])


def _predict(model, piece):
    if model is None:
        return piece['soh_now'].to_numpy(dtype=float)
    return np.asarray(model.predict(piece[FEATURES]),dtype=float)


def _train_best_by_tune(splits: pd.DataFrame):
    tr=splits[splits.evaluation_split.eq('train')]
    tu=splits[splits.evaluation_split.eq('tune')]
    evaluated=[]
    options=models()
    for name in MODEL_NAMES:
        model=options[name]
        if model is not None:
            model.fit(tr[FEATURES],tr.future_soh)
        pred=_predict(model,tu)
        frame=tu[['battery_id']].copy()
        frame['ae_pp']=100*np.abs(tu.future_soh.to_numpy()-pred)
        metrics=frame.groupby('battery_id')['ae_pp'].mean()
        evaluated.append({'model':name,'tune_mean_cell_mae_pp':float(metrics.mean()), 'tune_pooled_mae_pp':float(frame.ae_pp.mean())})
    selected=sorted(evaluated,key=lambda x:(x['tune_mean_cell_mae_pp'],x['model']))[0]['model']
    return selected, options[selected],evaluated


def run_chronological(cell_path, results_dir, horizons=(1,5,10), alpha=.10):
    target=Path(results_dir); target.mkdir(parents=True,exist_ok=True)
    cells=load_cells(cell_path)
    metrics=[]; predictions=[]; selection=[]; thresholds=[]; all_tuning=[]
    for h in horizons:
        if not isinstance(h,int) or h<1: raise ValueError('Horizon must be positive integer')
        d=chronological_partition(make_samples(cells,h),cells)
        best,model,tuning=_train_best_by_tune(d)
        for item in tuning: all_tuning.append({'horizon':h,**item})
        selection.append({'horizon':h,'selected_model':best})
        cal=d[d.evaluation_split.eq('calibrate')].copy()
        test=d[d.evaluation_split.eq('test')].copy()
        pred_cal=_predict(model,cal)
        residual_cal=np.abs(cal.future_soh.to_numpy()-pred_cal)
        q=conformal_radius(residual_cal,alpha)
        q_persistence=conformal_radius(np.abs(cal.future_soh.to_numpy()-cal.soh_now.to_numpy()),alpha)
        per_cell_q={name:conformal_radius(np.abs(g.future_soh.to_numpy()-_predict(model,g)),alpha) for name,g in cal.groupby('battery_id')}
        thresholds.append({'horizon':h,'selected_model':best,'calibration_n':len(cal),
                           'nominal_coverage':1-alpha,'pooled_radius_pp':100*q,
                           'persistence_radius_pp':100*q_persistence,
                           'calibration_end_cycle_by_cell':{str(k):int(g.target_cycle.max()) for k,g in cal.groupby('battery_id')}})
        pred=_predict(model,test)
        pers=test.soh_now.to_numpy(dtype=float)
        for i, r in enumerate(test.itertuples(index=False)):
            local_q=per_cell_q[r.battery_id]
            actual=float(r.future_soh)
            center=float(pred[i])
            data={'battery_id':r.battery_id,'horizon':h,'origin_cycle':int(r.discharge_index),
                  'target_cycle':int(r.target_cycle),'selected_model':best,
                  'actual_soh_percent':100*actual,'forecast_soh_percent':100*center,
                  'persistence_soh_percent':100*pers[i],
                  'persistence_interval_lower_percent':100*(pers[i]-q_persistence),
                  'persistence_interval_upper_percent':100*(pers[i]+q_persistence),
                  'persistence_interval_covers':bool(abs(actual-pers[i])<=q_persistence),
                  'pooled_interval_lower_percent':100*(center-q),'pooled_interval_upper_percent':100*(center+q),
                  'cell_interval_lower_percent':100*(center-local_q),'cell_interval_upper_percent':100*(center+local_q),
                  'pooled_interval_covers':bool(abs(actual-center)<=q),
                  'cell_interval_covers':bool(abs(actual-center)<=local_q),
                  'calibrated_pooled_radius_pp':100*q,'calibrated_cell_radius_pp':100*local_q,
                  'calibrated_persistence_radius_pp':100*q_persistence,
                  'data_context':'NASA_PCoE_18650_laboratory_capacity_not_EV_fault'}
            predictions.append(data)
        cur=[x for x in predictions if x['horizon']==h]
        for ident in sorted(test.battery_id.unique()):
            c=[r for r in cur if r['battery_id']==ident]
            x=np.array([r['actual_soh_percent'] for r in c]); yp=np.array([r['forecast_soh_percent'] for r in c]);pb=np.array([r['persistence_soh_percent'] for r in c])
            for mode in ['pooled','cell']:
                coverage=np.mean([r[mode+'_interval_covers'] for r in c]);radii=np.array([r['calibrated_'+mode+'_radius_pp'] for r in c])
                metrics.append({'horizon':h,'battery_id':ident,'n':len(c),'model':best,'interval_type':mode,
                                'mae_pp':float(np.mean(np.abs(yp-x))), 'persistence_mae_pp':float(np.mean(np.abs(pb-x))),
                                'nominal_coverage':1-alpha,'observed_coverage':float(coverage),
                                'mean_interval_width_pp':float(2*np.mean(radii)),
                                'persistence_observed_coverage':float(np.mean([r['persistence_interval_covers'] for r in c])),
                                'persistence_interval_width_pp':float(200*q_persistence)})
    pred_frame=pd.DataFrame(predictions)
    metrics_frame=pd.DataFrame(metrics)
    tuning_frame=pd.DataFrame(all_tuning)
    sel_frame=pd.DataFrame(selection)
    threshold_frame=pd.DataFrame([{k:v for k,v in t.items() if k!='calibration_end_cycle_by_cell'} for t in thresholds])
    pred_frame.to_csv(target/'test_forecasts_with_intervals.csv',index=False)
    metrics_frame.to_csv(target/'test_metrics_by_cell.csv',index=False)
    tuning_frame.to_csv(target/'tune_model_comparison.csv',index=False)
    threshold_frame.to_csv(target/'calibration_radii.csv',index=False)
    sel_frame.to_csv(target/'selected_models.csv',index=False)
    import json
    with (target/'protocol.json').open('w',encoding='utf8') as f:
        json.dump({'title':'HealthCar Iteration 14 lab SOH calibrated intervals',
                  'provenance':'NASA PCoE cells secondary extracted capacity sample; not in-vehicle telemetry',
                  'n_cells':int(cells.battery_id.nunique()),'n_observations':int(len(cells)),
                  'split_boundaries_by_target_fraction':[.50,.65,.80,1.0],
                  'split_names':list(PARTITIONS),'prediction_type':'rolling origin, observed SOH at t',
                  'interval_method':'split conformal ranked |y-pred| on held-out calibration targets',
                  'theoretical_coverage_claim':'none; time series dependent and possibly shifted; report empirical coverage only',
                  'fault_label_status':'none','failure_risk_prediction':False,
                  'conformal_alpha':alpha, 'horizon_details':thresholds},f,indent=2,ensure_ascii=False)
    return {'metrics':metrics_frame,'predictions':pred_frame,'tuning':tuning_frame,
            'models':sel_frame,'calibration':threshold_frame,'protocol':thresholds}


def research_interval_advice(lo_pct:float,hi_pct:float,ref_pct:float=80.0):
    """Non-vehicle, non-diagnostic research advice using ONLY the forecast interval."""
    if not (np.isfinite(lo_pct) and np.isfinite(hi_pct) and lo_pct <= hi_pct):
        raise ValueError('Invalid interval')
    if hi_pct < ref_pct:
        status='below_reference_in_lab_forecast'
        advice='Model interval is below the research SOH reference; repeat controlled capacity measurement before any decision.'
    elif lo_pct > ref_pct:
        status='above_reference_in_lab_forecast'
        advice='Model interval lies above the reference; continue observations; this does not establish EV safety.'
    else:
        status='reference_crossing_uncertain'
        advice='Reference crossing is uncertain; obtain more measured discharge cycles and repeat the forecast.'
    return {'status':status,'recommendation':advice,'scope':'laboratory cell only; no diagnosed fault or EV maintenance directive'}
