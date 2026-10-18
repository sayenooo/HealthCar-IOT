"""Iteration 17: NASA->CALCE external longitudinal laboratory SOH transfer.

Important: a research replay, not live EV fault detection. NASA data are fitted
and calibrated without any CALCE labels. Only already matured CALCE outcomes
can influence the online adaptation during the replay.
"""
from __future__ import annotations
from pathlib import Path
import json

import numpy as np
import pandas as pd

from .forecasting import load_cells, make_samples
from .cross_cell_soh import candidate_selection, fit, predict
from .soh_uncertainty import conformal_radius
from .online_soh_adaptation import run_prequential, summarize_replay

CALCE_URL = ('https://raw.githubusercontent.com/RanitDas21/'
             'CALCE_CS2_Battery_SOH_ML/main/CALCE_CS2_cycle_level_dataset.csv')
CALCE_SOURCE_SHA = '9941f8f388c16e2f67f8c7f0cb9f08ad04ac0dae'
SOURCE_NOTICE = ('Third-party derived CALCE CS2 laboratory discharge-capacity table; '
                 'not raw XLSX and not in-vehicle EV faults')
REQUIRED = {'battery_id', 'cycle_number', 'discharge_capacity_Ah'}


def load_calce(path: str | Path) -> tuple[pd.DataFrame, dict]:
    """Use raw extracted capacities; no future-informed cleaning or spike removal."""
    df = pd.read_csv(path)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError('CALCE CSV missing required fields: '+str(sorted(missing)))
    if df.empty or df[list(REQUIRED)].isna().any().any():
        raise ValueError('Missing CALCE capacity/cycle/asset identifier')
    df = df.copy()
    for name in ('cycle_number', 'discharge_capacity_Ah'):
        df[name] = pd.to_numeric(df[name], errors='raise')
    if (not np.isfinite(df[['cycle_number','discharge_capacity_Ah']].to_numpy(float)).all()
            or (df.discharge_capacity_Ah <= 0).any()
            or df.duplicated(['battery_id','cycle_number']).any()):
        raise ValueError('Invalid capacity or duplicate CALCE cycle')
    if not np.all(df.cycle_number == np.floor(df.cycle_number)):
        raise ValueError('Original cycle identifier must be integer')
    df = df.sort_values(['battery_id','cycle_number']).reset_index(drop=True)
    frames = []; gaps = {}
    for ident, group in df.groupby('battery_id',sort=True):
        if len(group) < 40:
            raise ValueError(f'Too few measurements for {ident}')
        if (np.diff(group.cycle_number.to_numpy()) <= 0).any():
            raise ValueError(f'Unsorted/duplicate cycle for {ident}')
        gaps[str(ident)] = int(np.sum(np.maximum(np.diff(group.cycle_number.to_numpy())-1,0)))
        g = group.copy()
        # Horizon refers to subsequent RECORDED cycles. Original CSV contains some
        # skipped cycle IDs; their temporal locations are retained for inspection.
        g['original_cycle_number'] = g['cycle_number'].astype(int)
        g['discharge_index'] = np.arange(1,len(g)+1,dtype=int)
        g['capacity_ah'] = g['discharge_capacity_Ah']
        frames.append(g)
    out = pd.concat(frames,ignore_index=True)
    # SOH anchor is the FIRST OBSERVED capacity for each cell, matching NASA.
    # This is known at issuance; it is never a future label.
    out['soh'] = out['capacity_ah'] / out.groupby('battery_id')['capacity_ah'].transform('first')
    meta = {'rows':len(out), 'cell_ids':sorted(out.battery_id.unique().tolist()),
            'rows_by_cell':out.groupby('battery_id').size().to_dict(),
            'original_cycle_id_gaps':gaps,
            'horizon_unit':'next recorded discharge measurements (not elapsed time)',
            'capacity_column':'discharge_capacity_Ah (not future-cleaned capacity)',
            'source':SOURCE_NOTICE,
            'source_url':CALCE_URL,'upstream_git_blob_sha':CALCE_SOURCE_SHA}
    return out,meta


def nasa_source_models(nasa_csv, horizons=(1,5,10), alpha=.1):
    """Fit/tune using B0005/6/7 only, calibrate on B0018; no external outcomes."""
    cells=load_cells(nasa_csv)
    expected={'B0005','B0006','B0007','B0018'}
    if set(cells.battery_id) != expected:
        raise ValueError('Expected four NASA reference cells')
    params={}
    for horizon in horizons:
        sample=make_samples(cells,horizon)
        fitting=sample[sample.battery_id!='B0018'].copy()
        calibration=sample[sample.battery_id=='B0018'].copy()
        selected,tuning,_,_=candidate_selection(fitting)
        model=fit(selected,fitting)
        cp=predict(selected,model,calibration)
        pp=predict('persistence',None,calibration)
        model_radius_pp=100*conformal_radius(np.abs(calibration.future_soh.to_numpy()-cp),alpha)
        persistence_radius_pp=100*conformal_radius(np.abs(calibration.future_soh.to_numpy()-pp),alpha)
        params[int(horizon)]={'selected_model':selected,'fitted_model':model,
            'source_radius_pp':float(model_radius_pp),
            'persistence_radius_pp':float(persistence_radius_pp),
            'fit_cells':['B0005','B0006','B0007'], 'calibration_cell':'B0018',
            'tuning':tuning.to_dict('records'),'source_calibration_n':len(calibration)}
    return params


def make_external_forecasts(calce:pd.DataFrame, source:dict) -> pd.DataFrame:
    """Frozen NASA predictors issued at each CALCE origin; future targets are labels only."""
    predictions=[]
    for h,source_model in sorted(source.items()):
        inputs=make_samples(calce,h)
        model_type=source_model['selected_model']
        guess=100*predict(model_type,source_model['fitted_model'],inputs)
        baseline=100*predict('persistence',None,inputs)
        for i,row in enumerate(inputs.itertuples(index=False)):
            p=float(guess[i]);b=float(baseline[i]);actual=100*float(row.future_soh)
            radius=source_model['source_radius_pp'];bp=source_model['persistence_radius_pp']
            predictions.append({
                'horizon':int(h),'heldout_cell':row.battery_id,
                'origin_cycle':int(row.discharge_index),'target_cycle':int(row.target_cycle),
                'selected_model':model_type,
                'true_soh_pct':actual,'selected_pred_soh_pct':p,
                'persistence_pred_soh_pct':b,
                'model_lower_pct':p-radius,'model_upper_pct':p+radius,
                'persistence_lower_pct':b-bp,'persistence_upper_pct':b+bp,
                'source_notice':SOURCE_NOTICE,
            })
    return pd.DataFrame(predictions)


def evaluate_external(nasa_csv, calce_csv, outdir, *, alpha=.1, history_window=30,
                      min_history=20):
    """Run the entire external experiment. No cross-domain refitting on CALCE."""
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    calce,meta=load_calce(calce_csv)
    source=nasa_source_models(nasa_csv,alpha=alpha)
    raw=make_external_forecasts(calce,source)
    replay=run_prequential(raw,history_window=history_window,
                           min_history=min_history,alpha=alpha)
    policy,per_cell=summarize_replay(replay)
    baseline=raw.assign(abs_error_pp=abs(raw.true_soh_pct-raw.persistence_pred_soh_pct),
                        covers=lambda x:(x.abs_error_pp<=x.persistence_upper_pct-x.persistence_pred_soh_pct))
    baseline=baseline.groupby(['horizon','heldout_cell']).agg(
        n=('covers','size'),persistence_mae_pp=('abs_error_pp','mean'),
        persistence_coverage=('covers','mean')).reset_index()
    per_cell=per_cell.merge(baseline,on=['horizon','heldout_cell'],how='left',validate='many_to_one')
    totals=[]
    for h in sorted(source):
        s=policy[policy.horizon==h].set_index('policy')
        g=baseline[baseline.horizon==h]
        weights=g.n.to_numpy()
        totals.append({
            'horizon':h,'n':int(s.loc['source_fixed','n']),
            'source_mae_pp':float(s.loc['source_fixed','mae_pp']),
            'online_mae_pp':float(s.loc['bias_and_radius','mae_pp']),
            'persistence_mae_pp':float(np.average(g.persistence_mae_pp,weights=weights)),
            'source_coverage':float(s.loc['source_fixed','coverage']),
            'online_coverage':float(s.loc['bias_and_radius','coverage']),
            'persistence_coverage':float(np.average(g.persistence_coverage,weights=weights)),
            'source_width_pp':float(s.loc['source_fixed','interval_width_pp']),
            'online_width_pp':float(s.loc['bias_and_radius','interval_width_pp']),
        })
    pooled=pd.DataFrame(totals)
    for fname,tab in [('calce_issued_forecasts.csv',raw),('calce_prequential_replay.csv',replay),
                      ('external_policy_summary.csv',policy),('external_per_cell.csv',per_cell),
                      ('external_pooled.csv',pooled)]:
        tab.to_csv(out/fname,index=False)
    meta.update({'source_training_domain':'NASA PCoE, 4 distinct cells (3 tune/fit + B0018 calibrate)',
         'test_domain':'CALCE CS2 6 different laboratory cells, not used for selecting models/parameters',
         'source_params':{str(h):{k:v for k,v in s.items() if k!='fitted_model'} for h,s in source.items()},
         'selection_protocol':'Source-only candidate selection and source-only empirical calibration',
         'evaluation_protocol':'rolling-origin external CALCE, matured feedback only',
         'history_window':history_window,'min_history':min_history,
         'research_caveats':['Third-party derived CALCE CSV: primary XLSX not audited here',
            'Only 6 related cells, so apparent coverage may not extrapolate',
            'Raw capacity spikes and near-depleted EOL records retained; can inflate interval width',
            'Interval widening is not a free improvement; report width with coverage',
            'CALCE datasets differ in test conditions from NASA',
            'No verified EV fault labels, no guaranteed prediction intervals']})
    (out/'protocol.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2,default=str),encoding='utf8')
    return {'pooled':pooled,'per_cell':per_cell,'policy':policy,'predictions':raw,'prequential':replay,'protocol':meta}
