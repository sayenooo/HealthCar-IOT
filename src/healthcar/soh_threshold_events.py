"""Iteration 18: first-passage laboratory SOH threshold research.

Use frozen leave-one-cell-out point forecasts from iteration 15 and separately
assess a capacity-threshold event. No diagnosis of vehicle failures. Inference
can access *only* SOH measured by the forecast origin and saved predictions.
The event first-passage cycle is looked up only during offline evaluation.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

HORIZONS = (1, 5, 10)
THRESHOLDS = (80., 75.)
FORECASTS = {
    'validation_selected': 'selected_pred_soh_pct',
    'mean_drift': 'mean_drift_pred_soh_pct',
    'persistence': 'persistence_pred_soh_pct',
    'interval_lower_review': 'model_lower_pct',
    'interval_upper_breach': 'model_upper_pct',
}
CONTEXT = 'NASA PCoE secondary-extraction laboratory discharge-capacity measurements; not EV failure labels'


def load_capacity(path: str | Path) -> pd.DataFrame:
    """Return indexed capacity/SOH measurements, respecting actual cycle IDs."""
    tab = pd.read_csv(path)
    required = {'battery_id','discharge_index','capacity_ah'}
    if not required.issubset(tab):
        raise ValueError('NASA data missing columns: '+str(sorted(required-set(tab))))
    if tab.empty or tab[list(required)].isna().any().any():
        raise ValueError('Missing NASA capacity/asset/cycle')
    data = tab.copy()
    for col in ['discharge_index','capacity_ah']:
        data[col] = pd.to_numeric(data[col], errors='raise')
    if (not np.isfinite(data[['discharge_index','capacity_ah']].to_numpy(float)).all()
        or (data.capacity_ah<=0).any() or (data.discharge_index<1).any()
        or (data.discharge_index!=np.floor(data.discharge_index)).any()
        or data.duplicated(['battery_id','discharge_index']).any()):
        raise ValueError('NASA measurements have invalid cycle/capacity or duplicate identifiers')
    data=data.sort_values(['battery_id','discharge_index']).reset_index(drop=True)
    data['soh_pct']=100*data.capacity_ah/data.groupby('battery_id').capacity_ah.transform('first')
    return data


def load_frozen_forecasts(path: str | Path) -> pd.DataFrame:
    """Read forecasts from the prior untouched leave-one-cell-out protocol."""
    tab=pd.read_csv(path)
    required={'horizon','heldout_cell','origin_cycle','target_cycle',*FORECASTS.values()}
    if not required.issubset(tab):
        raise ValueError('Frozen model predictions missing '+str(sorted(required-set(tab))))
    cols=['horizon','origin_cycle','target_cycle',*FORECASTS.values()]
    if tab.empty or tab[cols].isna().any().any() or not np.isfinite(tab[cols].to_numpy(float)).all():
        raise ValueError('Forecasts are non-finite or empty')
    if tab.duplicated(['horizon','heldout_cell','origin_cycle']).any():
        raise ValueError('Duplicated forecast origin')
    if not ((tab.target_cycle - tab.origin_cycle)==tab.horizon).all():
        raise ValueError('Forecast target does not match requested horizon')
    if set(tab.horizon.astype(int))!=set(HORIZONS):
        raise ValueError('Unexpected forecast horizons')
    return tab.copy()


def issue_alerts(predictions: pd.DataFrame, capacity: pd.DataFrame,
                 thresholds=THRESHOLDS) -> pd.DataFrame:
    """Time-t-only decisions; never reads the future target SOH or first breach.

    The separate capacity table supplies only the current observed measurement
    and is never used to retrain/recalibrate the existing frozen prediction.
    """
    previous=capacity[['battery_id','discharge_index','soh_pct']].rename(
        columns={'battery_id':'heldout_cell','discharge_index':'origin_cycle','soh_pct':'soh_at_issue_pct'})
    merged=predictions.merge(previous,on=['heldout_cell','origin_cycle'],how='left',validate='many_to_one')
    if merged.soh_at_issue_pct.isna().any():
        raise ValueError('Missing available-at-issue SOH for a forecast origin')
    result=[]
    for th in thresholds:
        if not np.isfinite(th) or not 0 < th < 100:
            raise ValueError('Threshold must be in (0,100)')
        g=merged[['heldout_cell','horizon','origin_cycle','target_cycle','soh_at_issue_pct',*FORECASTS.values()]].copy()
        g['threshold_pct']=float(th)
        g['eligible_at_issue']=g.soh_at_issue_pct>th
        for method,col in FORECASTS.items():
            g[method+'_alert']=(g[col]<=th)&g.eligible_at_issue
        # Three-level *research* advisory, not an OEM safety decision
        g['advisory']=np.select(
            [g.validation_selected_alert, g.interval_lower_review_alert],
            ['predicted_threshold_breach','uncertainty_review'],
            default='no_predicted_breach')
        result.append(g)
    return pd.concat(result,ignore_index=True)


def first_passage_cycles(capacity: pd.DataFrame, thresholds=THRESHOLDS) -> pd.DataFrame:
    """Evaluation-only! A true event is the FIRST observed SOH at/below th."""
    rows=[]
    for (cell), g in capacity.groupby('battery_id',sort=True):
        for th in thresholds:
            hits=g[g.soh_pct<=th]
            rows.append({'heldout_cell':cell,'threshold_pct':float(th),
                         'first_breach_cycle':None if hits.empty else int(hits.discharge_index.iloc[0]),
                         'last_observed_cycle':int(g.discharge_index.iloc[-1]),
                         'ever_observed':bool(not hits.empty)})
    return pd.DataFrame(rows)


def evaluate_issued(issued: pd.DataFrame, capacity: pd.DataFrame):
    """Add outcomes retrospectively; first-passage is NOT read by issue_alerts."""
    first=first_passage_cycles(capacity,sorted(issued.threshold_pct.unique()))
    scored=issued.merge(first,on=['heldout_cell','threshold_pct'],validate='many_to_one')
    # After first passage, this is no longer a 'first future crossing'. If no
    # event is observed, targets must still lie in the observed study period.
    before=(scored.eligible_at_issue &
            (scored.first_breach_cycle.isna() | (scored.origin_cycle<scored.first_breach_cycle)) &
            (scored.target_cycle<=scored.last_observed_cycle))
    scored=scored.loc[before].copy()
    scored['crosses_within_horizon']=(scored.first_breach_cycle.notna() &
        (scored.first_breach_cycle<=scored.target_cycle))
    scored['cycles_until_breach']=scored.first_breach_cycle-scored.origin_cycle
    metrics=[]
    for (th,h),g in scored.groupby(['threshold_pct','horizon'],sort=True):
        truth=g.crosses_within_horizon.to_numpy(dtype=bool)
        for method in FORECASTS:
            signal=g[method+'_alert'].to_numpy(dtype=bool)
            tp=int(np.sum(signal&truth));fp=int(np.sum(signal&~truth))
            fn=int(np.sum(~signal&truth));tn=int(np.sum(~signal&~truth))
            metrics.append({'threshold_pct':th,'horizon':h,'policy':method,
                'eligible_forecasts':len(g),'positive_origins':int(truth.sum()),
                'tp':tp,'fp_early_or_outside_horizon':fp,'fn':fn,'tn':tn,
                'precision':None if tp+fp==0 else tp/(tp+fp),
                'recall':None if tp+fn==0 else tp/(tp+fn),
                'specificity':None if tn+fp==0 else tn/(tn+fp),
                'alert_per_100_origins':100*float(signal.mean()),
                'false_early_per_100_origins':100*fp/len(g)})
    cell_rows=[]
    for (th,h,cell),g in scored.groupby(['threshold_pct','horizon','heldout_cell'],sort=True):
        event = g.first_breach_cycle.iloc[0]
        for method in FORECASTS:
            alerts=g[g[method+'_alert']].sort_values('origin_cycle')
            eligible_hits=g[g.crosses_within_horizon]
            valid_alerts=eligible_hits[eligible_hits[method+'_alert']]
            cell_rows.append({'threshold_pct':th,'horizon':h,'heldout_cell':cell,
                'policy':method,'first_breach_cycle':int(event) if pd.notna(event) else None,
                'eligible_origins':len(g),'positive_origins':len(eligible_hits),
                'alert_origins':len(alerts),
                'first_alert_cycle':int(alerts.origin_cycle.iloc[0]) if len(alerts) else None,
                'first_in_horizon_alert_cycle':int(valid_alerts.origin_cycle.iloc[0]) if len(valid_alerts) else None,
                'in_horizon_lead_cycles':int(event-valid_alerts.origin_cycle.iloc[0]) if len(valid_alerts) and pd.notna(event) else None,
                'had_timely_warning':bool(len(valid_alerts)>0)})
    return scored,pd.DataFrame(metrics),pd.DataFrame(cell_rows),first


def run_threshold_study(capacity_csv,forecast_csv,outdir):
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    capacity=load_capacity(capacity_csv)
    forecasts=load_frozen_forecasts(forecast_csv)
    if set(capacity.battery_id)!=set(forecasts.heldout_cell):
        raise ValueError('Lab asset identifiers must agree')
    issued=issue_alerts(forecasts,capacity)
    scored,metrics,per_cell,first=evaluate_issued(issued,capacity)
    for name,tab in [('issued_alerts.csv',issued),('eligible_outcomes.csv',scored),
                     ('threshold_comparison.csv',metrics),('per_cell_lead_time.csv',per_cell),
                     ('first_passage_audit.csv',first)]:
        tab.to_csv(out/name,index=False)
    provenance={'experiment':'Iteration 18 / pre-existing frozen NASA leave-one-cell-out forecasts',
       'data_context':CONTEXT,'events':'first observed laboratory cell SOH <= illustrative threshold',
       'thresholds_pct':list(THRESHOLDS),'horizons_recorded_discharge_cycles':list(HORIZONS),
       'capacity_sha256':hashlib.sha256(Path(capacity_csv).read_bytes()).hexdigest(),
       'frozen_predictions_sha256':hashlib.sha256(Path(forecast_csv).read_bytes()).hexdigest(),
       'cells':capacity.battery_id.unique().tolist(),
       'unique_real_events_at_80pct':int(first[first.threshold_pct==80].ever_observed.sum()),
       'unique_real_events_at_75pct':int(first[first.threshold_pct==75].ever_observed.sum()),
       'calibration_and_model_selection':'Unchanged earlier leave-one-battery-out (Iteration 15); no retraining on heldout',
       'evaluation_label_definition':'breach already observed anywhere from origin+1 through origin+h; first-passage only',
       'selection_note':'Illustrative 80% primary and 75% sensitivity, not OEM diagnostic thresholds',
       'limitations':['Only four independent laboratory cells; time-window samples are correlated',
         'Not a vehicle failure or maintenance-label dataset',
         'Measured discharge capacity must be available at each forecast origin',
         'Crossing can be transient/noisy; no confirmed safety failure',
         'Early alert outside the chosen window is not necessarily a false battery fault',
         'Intervals are heuristic empirical bands without coverage guarantees',
         'No right-censored negatives scored beyond last measured horizon']}
    (out/'research_protocol.json').write_text(json.dumps(provenance,indent=2,ensure_ascii=False),encoding='utf8')
    return {'issued':issued,'scored':scored,'metrics':metrics,'per_cell':per_cell,'events':first,'provenance':provenance}
