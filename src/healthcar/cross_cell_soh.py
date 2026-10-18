"""Iteration 15: unseen-cell NASA SOH rolling-origin evaluation.

Four laboratory cells; hold out a WHOLE cell on every outer fold.
For each outer fold, of the 3 other cells, 2 are for fitting/model choice and
1 independent cell for residual interval calibration. The held-out test cell
never contributes labels to model choice, training or calibration.

Model choice uses later target cycles in the TWO fit cells, with earlier target
cycles for fit. After choice, refit on both fit cells. The third cell is NEVER
used in fitting or tuning; it calibrates a nominal 90% empirical interval.
This is not a calibrated EV failure probability or a conformal guarantee for
correlated / shifted batteries. Test cell SOH at forecast origin is known.
"""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.base import clone
from .forecasting import FEATURES, load_cells, make_samples, models
from .soh_uncertainty import conformal_radius

CANDIDATES = ('persistence', 'drift_from_origin', 'ridge', 'random_forest')
HORIZONS = (1, 5, 10)
CONTEXT = 'NASA PCoE lab 18650: rolling origin; no vehicle failure labels'


def _drift_from_origin(d:pd.DataFrame)->np.ndarray:
    """Conservative long-term mean fade estimate from first measured SOH to t."""
    now=d['soh_now'].to_numpy(float)
    idx=d['discharge_index'].to_numpy(float)
    rate=np.clip((1.0-now)/np.maximum(idx-1,1),0.0,0.01)
    return now-rate*d['horizon'].to_numpy(int)


def predict(candidate, model, d:pd.DataFrame)->np.ndarray:
    if candidate == 'persistence':
        return d['soh_now'].to_numpy(dtype=float)
    if candidate == 'drift_from_origin':
        return _drift_from_origin(d)
    if candidate not in ('ridge','random_forest') or model is None:
        raise ValueError(f'Unknown model or missing fitted estimator: {candidate}')
    return np.asarray(model.predict(d[FEATURES]), dtype=float)


def fit(candidate, d:pd.DataFrame):
    if candidate in ('persistence','drift_from_origin'):
        return None
    if candidate not in ('ridge','random_forest'):
        raise ValueError(candidate)
    model=clone(models()[candidate])
    model.fit(d[FEATURES],d['future_soh'])
    return model


def partition_fitting_cells(d:pd.DataFrame, ratio=.75):
    """Strictly split by *target cycle* separately for both fit cells."""
    train=[]; tune=[]
    for ident,g in d.groupby('battery_id'):
        lim=int(np.floor(g['target_cycle'].max()*ratio))
        tr=g[g['target_cycle']<=lim].copy()
        tu=g[g['target_cycle']>lim].copy()
        if len(tr)<20 or len(tu)<10 or tr['target_cycle'].max()>=tu['target_cycle'].min():
            raise ValueError(f'Insufficient chronological split: {ident}')
        train.append(tr);tune.append(tu)
    return pd.concat(train,ignore_index=True),pd.concat(tune,ignore_index=True)


def _mae_pp(d,p):
    return float(np.mean(np.abs(d['future_soh'].to_numpy(float)-p))*100)


def candidate_selection(source_fit:pd.DataFrame):
    train,tune=partition_fitting_cells(source_fit)
    scores=[]
    for name in CANDIDATES:
        mdl=fit(name,train)
        p=predict(name,mdl,tune)
        per_cell=tune.assign(abs_error_pp=100*np.abs(tune['future_soh'].to_numpy()-p)).groupby('battery_id')['abs_error_pp'].mean()
        scores.append({'model':name,'tune_mean_cell_mae_pp':float(per_cell.mean()),
                       'tune_pooled_mae_pp':float(np.mean(100*np.abs(tune['future_soh'].to_numpy()-p))),
                       'tuning_samples':len(tune)})
    # deterministic tie break: prefer simpler baseline
    selected=min(scores,key=lambda x:(x['tune_mean_cell_mae_pp'],CANDIDATES.index(x['model'])))['model']
    return selected,pd.DataFrame(scores),train,tune


def evaluate_unseen_cells(path, out_dir, horizons=HORIZONS, alpha=.10):
    if not (0 < alpha < 1):raise ValueError('alpha must be in (0,1)')
    cells=load_cells(path)
    ids=sorted(cells['battery_id'].unique())
    if len(ids)!=4:raise ValueError('This four-cell protocol requires exactly four independent asset IDs')
    if len(set(horizons))!=len(horizons) or any(not isinstance(h,int) or h<1 for h in horizons):
        raise ValueError('Invalid horizons')
    predictions=[]; folds=[]; tune_rows=[]; calibration=[]; train_provenance=[]
    for horizon in horizons:
        d=make_samples(cells,horizon)
        if d['battery_id'].nunique()!=4:raise ValueError('Missing usable heldout samples')
        for heldout_id in ids:
            # rotate calibration among the three remaining sources, avoiding test always
            others=[i for i in ids if i!=heldout_id]
            cal_id=others[ids.index(heldout_id)%3]
            fit_ids=[i for i in others if i!=cal_id]
            fit_source=d[d.battery_id.isin(fit_ids)].copy()
            cal=d[d.battery_id==cal_id].copy()
            test=d[d.battery_id==heldout_id].copy()
            selected,scores,tr,tu=candidate_selection(fit_source)
            final_model=fit(selected,fit_source)
            pred_cal=predict(selected,final_model,cal)
            pred_test=predict(selected,final_model,test)
            cal_pers=predict('persistence',None,cal)
            test_pers=predict('persistence',None,test)
            q=conformal_radius(np.abs(cal.future_soh.to_numpy()-pred_cal),alpha)
            qp=conformal_radius(np.abs(cal.future_soh.to_numpy()-cal_pers),alpha)
            if not (np.isfinite(q) and np.isfinite(qp)):
                raise ValueError(f'Calibration too short: {cal_id}, h={horizon}')
            outer={'horizon':horizon,'heldout_cell':heldout_id,'calibration_cell':cal_id,
                   'fit_cells':','.join(fit_ids),'selected_model':selected,
                   'test_n':len(test),'calibration_n':len(cal),
                   'test_model_mae_pp':_mae_pp(test,pred_test),
                   'test_persistence_mae_pp':_mae_pp(test,test_pers),
                   'test_mean_drift_mae_pp':_mae_pp(test,_drift_from_origin(test)),
                   'model_interval_coverage':float(np.mean(np.abs(test.future_soh.to_numpy()-pred_test)<=q)),
                   'persistence_interval_coverage':float(np.mean(np.abs(test.future_soh.to_numpy()-test_pers)<=qp)),
                   'model_interval_width_pp':float(200*q),
                   'persistence_interval_width_pp':float(200*qp),
                   'improves_on_persistence':bool(_mae_pp(test,pred_test)<_mae_pp(test,test_pers))}
            folds.append(outer)
            train_provenance.append({'horizon':horizon,'heldout_cell':heldout_id,
                  'fit_ids':fit_ids,'calibration_cell':cal_id,
                  'fit_target_cycle_last_by_cell':{i:int(fit_source.loc[fit_source.battery_id==i,'target_cycle'].max()) for i in fit_ids},
                  'tune_target_cycle_first_by_cell':{i:int(tu.loc[tu.battery_id==i,'target_cycle'].min()) for i in fit_ids},
                  'train_target_cycle_last_by_cell':{i:int(tr.loc[tr.battery_id==i,'target_cycle'].max()) for i in fit_ids},
                  'source_disjoint':bool(set(fit_ids).isdisjoint([cal_id,heldout_id]) and cal_id!=heldout_id),
                  'model_selected_on':fit_ids,'model_retrained_on':fit_ids,
                  'test_targets_used_in_fit_tune_calibration':False})
            for x in scores.to_dict('records'):
                tune_rows.append({'horizon':horizon,'heldout_cell':heldout_id,'calibration_cell':cal_id,**x,'selected':x['model']==selected})
            calibration.append({'horizon':horizon,'heldout_cell':heldout_id,'calibration_cell':cal_id,
                                'model_radius_pp':float(100*q),'persistence_radius_pp':float(100*qp),'nominal_coverage':1-alpha})
            for j,row in enumerate(test.itertuples(index=False)):
                actual=100*float(row.future_soh)
                p=100*float(pred_test[j]); b=100*float(test_pers[j]); trend=100*float(_drift_from_origin(test.iloc[[j]])[0])
                predictions.append({'horizon':horizon,'heldout_cell':heldout_id,
                   'origin_cycle':int(row.discharge_index),'target_cycle':int(row.target_cycle),
                   'selected_model':selected,'true_soh_pct':actual,
                   'selected_pred_soh_pct':p,'persistence_pred_soh_pct':b,'mean_drift_pred_soh_pct':trend,
                   'model_lower_pct':p-100*q,'model_upper_pct':p+100*q,
                   'persistence_lower_pct':b-100*qp,'persistence_upper_pct':b+100*qp,
                   'model_covers':bool(abs(actual-p)<=100*q),
                   'persistence_covers':bool(abs(actual-b)<=100*qp),
                   'provenance':CONTEXT})
    metrics=pd.DataFrame(folds)
    pred=pd.DataFrame(predictions)
    selected=pd.DataFrame(tune_rows)
    calib=pd.DataFrame(calibration)
    out=Path(out_dir);out.mkdir(parents=True,exist_ok=True)
    for file,table in [('heldout_cell_metrics.csv',metrics),('heldout_cell_predictions.csv',pred),
                       ('inner_validation_comparison.csv',selected),('cross_cell_calibration.csv',calib)]:
        table.to_csv(out/file,index=False)
    by_h=[]
    for h,g in metrics.groupby('horizon'):
        by_h.append({'horizon':h,'cells':len(g),'test_samples':int(g.test_n.sum()),
            'mean_cell_model_mae_pp':float(g.test_model_mae_pp.mean()),
            'mean_cell_persistence_mae_pp':float(g.test_persistence_mae_pp.mean()),
            'mean_cell_drift_mae_pp':float(g.test_mean_drift_mae_pp.mean()),
            'pooled_drift_mae_pp':float(np.mean(np.abs(pred.loc[pred.horizon==h,'true_soh_pct'] - pred.loc[pred.horizon==h,'mean_drift_pred_soh_pct']))),
            'pooled_model_mae_pp':float(np.average(g.test_model_mae_pp,weights=g.test_n)),
            'pooled_persistence_mae_pp':float(np.average(g.test_persistence_mae_pp,weights=g.test_n)),
            'mean_cell_model_coverage':float(g.model_interval_coverage.mean()),
            'mean_cell_persistence_coverage':float(g.persistence_interval_coverage.mean()),
            'pooled_model_coverage':float(np.average(g.model_interval_coverage,weights=g.test_n)),
            'pooled_persistence_coverage':float(np.average(g.persistence_interval_coverage,weights=g.test_n)),
            'model_beats_persistence_on_cells':int(g.improves_on_persistence.sum()),
            'mean_model_width_pp':float(g.model_interval_width_pp.mean()),
            'mean_persistence_width_pp':float(g.persistence_interval_width_pp.mean())})
    summary=pd.DataFrame(by_h);summary.to_csv(out/'summary_by_horizon.csv',index=False)
    meta={'project':'HealthCar | Iteration 15: unseen laboratory cell generalization',
          'data_source':'NASA PCoE secondary capacity extraction, lab 18650 not in-vehicle EV',
          'source_file':str(path),'n_raw_capacity_records':len(cells),'cells':ids,
          'test_design':'whole battery held out; among remaining 3 use two for time-split tuning and fitting, third for calibration',
          'prediction_type':'rolling origin: capacity from unknown test cell at cycle t is observed; predict at t+h',
          'fit_features':FEATURES,'nominal_interval_coverage':1-alpha,
          'valid_coverage_guarantee':'none; time correlation and across-cell distribution shift break exchangeability',
          'fault_labels':False,'ev_pack_maintenance_prediction':False,
          'outer_roles':train_provenance,
          'caution':'Only 4 cells. Same laboratory family. No validated fault prediction; do not interpret as real EV maintenance intervention.'}
    (out/'protocol.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf8')
    return {'metrics':metrics,'predictions':pred,'tuning':selected,'calibration':calib,'summary':summary,'protocol':meta}
