"""Iteration 19: evidence-locked, research-only release decisions.

This module never diagnoses a vehicle, computes fault risk, or joins sensor
observations from unrelated physical assets. The audit verifies supplied result
files, not unseen original raw source measurements. Fail closed on mismatches.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import hashlib
import json
import math

import numpy as np
import pandas as pd

EvidenceKind = Literal['field_ev_trip', 'stationary_pack', 'laboratory_cell']
Capability = Literal['operating_pattern_review', 'capacity_forecast', 'lab_threshold_research', 'vehicle_failure_probability', 'repair_decision', 'fleet_soh_prediction']


class UnsupportedResearchClaim(ValueError):
    """An evidentially unsupported prediction or clinical-style inference."""


@dataclass(frozen=True)
class EvidenceAsset:
    asset_id: str
    context: EvidenceKind
    source: str
    allowed_capabilities: tuple[str, ...]
    labels: str
    limitation: str


EVIDENCE_ASSETS = (
    EvidenceAsset(
        'BMW_I3_EIGHT_DRIVING_TRIPS', 'field_ev_trip',
        'https://github.com/HardikJain98/Temperature-Prediction-in-EVs/tree/master/dataset',
        ('operating_pattern_review',), 'NO_CONFIRMED_FAULT_LABELS',
        'Eight trips of one vehicle model; quantized 10-second aggregates; cannot diagnose faults.'),
    EvidenceAsset(
        'TESLA_MODEL3_SHORT_TRIP', 'field_ev_trip',
        'https://github.com/SUNY-MEC-MEIC-Lab/EV-PINO',
        ('operating_pattern_review',), 'NO_CONFIRMED_FAULT_LABELS',
        'Short single trip, driving power only; no BMS state or confirmed failures.'),
    EvidenceAsset(
        'BOLT_STATIONARY_PACK', 'stationary_pack',
        'https://github.com/finepos/bolt-bicm-empirical-data',
        ('operating_pattern_review',), 'NO_CONFIRMED_FAULT_LABELS',
        'Standalone pack, not in an operating automobile; excludes vehicle repair.'),
    EvidenceAsset(
        'NASA_CAPACITY_AGING', 'laboratory_cell',
        'https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/',
        ('capacity_forecast', 'lab_threshold_research'), 'MEASURED_LAB_CAPACITY_ONLY',
        'Small cells; observed discharge-cycle capacity, not car failure data.'),
    EvidenceAsset(
        'CALCE_EXTERNAL_CS2', 'laboratory_cell',
        'https://github.com/RanitDas21/CALCE_CS2_Battery_SOH_ML/blob/main/CALCE_CS2_cycle_level_dataset.csv',
        ('capacity_forecast',), 'MEASURED_LAB_CAPACITY_ONLY',
        'Six lab cells in author-extracted CSV; available aggregate results, not original XLSX.'),
)
ASSETS_BY_ID = {e.asset_id: e for e in EVIDENCE_ASSETS}


def authorize_research_claim(asset_id: str, capability: Capability, *, target_asset_id: str | None = None) -> dict:
    """Return an approved research *scope*, otherwise reject before any output.

    Cross-asset inference is rejected even if the assets have the same context.
    This API intentionally exposes no severity, failure probability or repair command.
    """
    if asset_id not in ASSETS_BY_ID:
        raise UnsupportedResearchClaim('Unrecognized evidence asset')
    asset = ASSETS_BY_ID[asset_id]
    if target_asset_id is not None and target_asset_id != asset_id:
        raise UnsupportedResearchClaim('Cross-asset inference has no linking observations')
    if capability not in asset.allowed_capabilities:
        raise UnsupportedResearchClaim(f'{capability}: no validated evidence on {asset_id}')
    return {
        'asset_id': asset_id, 'physical_context': asset.context,
        'capability': capability, 'evidence_level': 'RESEARCH_ONLY',
        'source_url': asset.source, 'label_status': asset.labels,
        'fault_probability': None, 'repair_instruction': None,
        'limitation': asset.limitation,
    }


def _load(path: Path, required: set[str]) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f'Missing research result: {path}')
    d = pd.read_csv(path)
    if d.empty or not required.issubset(d.columns):
        raise ValueError(f'Corrupt/missing report fields: {path.name}; missing {required-set(d.columns)}')
    return d


def _finite(data: pd.DataFrame, cols: tuple[str, ...]):
    x = data[list(cols)].to_numpy(dtype=float)
    if not np.isfinite(x).all():
        raise ValueError('Research evidence has missing/nonfinite numerical values')


def _close(actual: float, expected: float, tolerance: float, name: str):
    if not (math.isfinite(actual) and math.isfinite(expected)) or abs(actual-expected)>tolerance:
        raise ValueError(f'Evidence disagreement for {name}: {actual:.6f} vs {expected:.6f}')


def evidence_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_research_results(root: str | Path) -> dict:
    """Verify *locally stored research outputs* against their aggregate summaries.

    Audit does not re-download raw BMW/CALCE files. Separately label original
    source verification, local result reproducibility and external validity.
    """
    root = Path(root)
    bdir=root/'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS'
    ndir=root/'results/iteration15/REAL_NASA_UNSEEN_CELL'
    cdir=root/'results/iteration17/EXTERNAL_CALCE_CROSS_LAB'
    edir=root/'results/iteration18/NASA_EARLY_WARNING'
    w=_load(bdir/'heldout_monitoring.csv',{'trip_id','power_kw','predicted_power_kw','combined_alert','notification','global_residual_alert','regime_residual_alert'})
    m=_load(bdir/'leave_one_trip_out_metrics.csv',{'test_trip','n_test','test_mae_kw','median_baseline_mae_kw','regime_flags','global_flags','notifications'})
    ref=json.loads((bdir/'results_summary.json').read_text('utf-8'))
    if len(w)!=563 or len(m)!=8 or w.trip_id.nunique()!=8 or m.test_trip.nunique()!=8:
        raise ValueError('BMW evidence count / trip IDs inconsistent')
    _finite(w,('power_kw','predicted_power_kw'))
    n=0; weighted=0.
    for _,r in m.iterrows():
        g=w[w.trip_id==r.test_trip]
        _close(len(g),float(r.n_test),0,'BMW test rows')
        mae=float(np.abs(g.power_kw-g.predicted_power_kw).mean())
        _close(mae,float(r.test_mae_kw),1e-10,'BMW held-out MAE')
        for col,expected in [('combined_alert','regime_flags'),('notification','notifications')]:
            _close(int(g[col].sum()),int(r[expected]),0,f'{r.test_trip}:{col}')
        n+=len(g);weighted+=mae*len(g)
    bm_mae=weighted/n
    _close(bm_mae,float(ref['pooled_test_mae_kw']),1e-9,'BMW pooled MAE')
    bm_baseline=float(np.average(m.median_baseline_mae_kw,weights=m.n_test))
    _close(bm_baseline,float(ref['pooled_baseline_mae_kw']),1e-9,'BMW baseline')
    _close(int(w.combined_alert.sum()),int(ref['regime_flag_count']),0,'BMW review flags')
    _close(int(w.notification.sum()),int(ref['notification_count']),0,'BMW notices')
    if not (w['combined_alert'].isin([True,False]).all() and w['notification'].isin([True,False]).all()):
        raise ValueError('Bad research flags')

    nasa=_load(ndir/'heldout_cell_predictions.csv',{'horizon','heldout_cell','selected_pred_soh_pct','persistence_pred_soh_pct','true_soh_pct','model_covers'})
    summary=_load(ndir/'summary_by_horizon.csv',{'horizon','test_samples','cells','pooled_model_mae_pp','pooled_persistence_mae_pp','pooled_model_coverage'})
    _finite(nasa,('true_soh_pct','selected_pred_soh_pct','persistence_pred_soh_pct'))
    if nasa.heldout_cell.nunique()!=4 or set(nasa.horizon)!={1,5,10} or len(nasa)!=1784:
        raise ValueError('NASA cell or horizon mismatch')
    nasa_rows=[]
    for _,r in summary.sort_values('horizon').iterrows():
        g=nasa[nasa.horizon==r.horizon]
        _close(len(g),r.test_samples,0,'NASA row count')
        _close(g.heldout_cell.nunique(),r.cells,0,'NASA cell count')
        mae=float(np.abs(g.selected_pred_soh_pct-g.true_soh_pct).mean())
        persistence=float(np.abs(g.persistence_pred_soh_pct-g.true_soh_pct).mean())
        coverage=float(g.model_covers.mean())
        _close(mae,float(r.pooled_model_mae_pp),1e-8,'NASA cross-cell MAE')
        _close(persistence,float(r.pooled_persistence_mae_pp),1e-8,'NASA persistence MAE')
        _close(coverage,float(r.pooled_model_coverage),1e-8,'NASA coverage')
        nasa_rows.append({'horizon_cycles':int(r.horizon),'independent_cells':4,'forecast_origins':len(g),
                          'selected_mae_pp':round(mae,4),'persistence_mae_pp':round(persistence,4),
                          'selected_coverage':round(coverage,4)})

    # External aggregate check: count and weighted pooled means from six cells.
    ext=_load(cdir/'externally_verified_per_cell.csv',{'cell','horizon','n','source_mae_pp','source_coverage','source_width_pp','online_coverage','online_width_pp'})
    ext_summary=_load(cdir/'externally_verified_pooled.csv',{'horizon','n','source_mae_pp','source_coverage','source_width_pp','online_coverage','online_width_pp'})
    if ext.cell.nunique()!=6 or len(ext)!=18:
        raise ValueError('CALCE aggregate cell count mismatch')
    ext_rows=[]
    for _,r in ext_summary.iterrows():
        g=ext[ext.horizon==r.horizon]
        if len(g)!=6: raise ValueError('CALCE missing source cell')
        _close(g.n.sum(),r.n,0,'CALCE pooled count')
        for metric in ['source_mae_pp','source_coverage','source_width_pp','online_coverage','online_width_pp']:
            _close(float(np.average(g[metric],weights=g.n)),float(r[metric]),.00011,'CALCE '+metric)
        ext_rows.append({'horizon_cycles':int(r.horizon),'external_cells':6,'forecast_origins':int(r.n),
                         'nasa_fixed_coverage':round(float(r.source_coverage),4),
                         'nasa_fixed_width_pp':round(float(r.source_width_pp),3),
                         'online_coverage':round(float(r.online_coverage),4),
                         'online_width_pp':round(float(r.online_width_pp),3),
                         'source_record_verification':'AGGREGATES_ONLY_IN_LOCAL_PACKAGE'})

    # Independent recalculation of threshold confusion counts from issued flags/outcomes.
    ev=_load(edir/'eligible_outcomes.csv',{'threshold_pct','horizon','crosses_within_horizon','validation_selected_alert','mean_drift_alert','persistence_alert'})
    th=_load(edir/'threshold_comparison.csv',{'threshold_pct','horizon','policy','tp','fn','fp_early_or_outside_horizon','positive_origins'})
    for _,r in th.iterrows():
        if r.policy not in {'validation_selected','mean_drift','persistence','interval_lower_review','interval_upper_breach'}:
            raise ValueError('Unrecognized threshold policy')
        g=ev[(ev.threshold_pct==r.threshold_pct)&(ev.horizon==r.horizon)]
        if g.empty:raise ValueError('Missing event evaluation subset')
        y=g.crosses_within_horizon.to_numpy(dtype=bool)
        flag=g[f'{r.policy}_alert'].to_numpy(dtype=bool)
        for calc,label in [(int(np.sum(y&flag)),'tp'),(int(np.sum(y&~flag)),'fn'),
                           (int(np.sum(~y&flag)),'fp_early_or_outside_horizon'),(int(y.sum()),'positive_origins')]:
            _close(calc,float(r[label]),0,'LAB threshold '+label)
    threshold=th[(th.threshold_pct==80)&(th.horizon==10)&(th.policy.isin(['validation_selected','mean_drift','persistence']))]
    if len(threshold)!=3:raise ValueError('Incomplete threshold comparison')
    crossing={x.policy:{'window_true_positives':int(x.tp),'window_positives':int(x.positive_origins),
                       'premature_window_alerts':int(x.fp_early_or_outside_horizon)}
              for _,x in threshold.iterrows()}
    result={
      'release':'HealthCar Iteration 19 - evidence-locked research audit',
      'scope':'RESEARCH_ONLY; not validated onboard failure prediction or vehicle repair',
      'data_evidence':{'bmw':{'road_ev_trips':8,'derived_windows':n,'mae_kw':round(bm_mae,4),
                             'baseline_mae_kw':round(bm_baseline,4),'review_flags':int(w.combined_alert.sum()),
                             'notifications':int(w.notification.sum()),'source':'REAL_TRIP_QUANTIZED_AGGREGATES',
                             'no_fault_ground_truth':True},
                       'nasa':nasa_rows,'calce':ext_rows,'nasa_lab_threshold_80pct_h10':crossing},
      'asset_registry':[{
          'asset_id':e.asset_id,'context':e.context,'allowed_capabilities':list(e.allowed_capabilities),
          'ground_truth_status':e.labels,'source_url':e.source,'limitation':e.limitation,
        } for e in EVIDENCE_ASSETS],
      'release_gates':{
          'field_operational_screening':'RESEARCH_ONLY',
          'lab_capacity_forecast':'RESEARCH_ONLY',
          'lab_first_threshold_crossing':'RESEARCH_ONLY',
          'road_ev_soh_inference':'BLOCKED_NO_MATCHED_LONGITUDINAL_PACK_LABELS',
          'vehicle_failure_probability':'BLOCKED_NO_VALIDATED_FAILURE_LABELS',
          'repair_replacement_decision':'BLOCKED_NO_OEM_POLICY_OR_FAULT_GROUND_TRUTH'},
      'warnings':[
        'BMW power derived from quantized voltage/current means, not the original raw-power integration.',
        'BMW trip holdouts all involve one vehicle model; no independent-fleet validation.',
        'NASA/CALCE metrics report many correlated forecast origins, not independent battery failures.',
        'CALCE locally stored record-level source data absent; audit checks published aggregates, not original XLSX.',
        'NASA laboratory first-passage threshold is illustrative 80%, not vehicle OEM repair criterion.',
        'No diagnosis, RUL-to-component-failure estimates, or false-fault-alarm specificity can be claimed.'
      ],
      'file_sha256':{}
    }
    for rel in [bdir/'heldout_monitoring.csv',bdir/'leave_one_trip_out_metrics.csv',
                ndir/'heldout_cell_predictions.csv',ndir/'summary_by_horizon.csv',
                cdir/'externally_verified_per_cell.csv',cdir/'externally_verified_pooled.csv',
                edir/'eligible_outcomes.csv',edir/'threshold_comparison.csv']:
        result['file_sha256'][str(rel.relative_to(root)).replace('\\','/')]=evidence_hash(rel)
    return result


def save_audit(root: str | Path, outdir: str | Path) -> dict:
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    report=audit_research_results(root)
    (out/'evidence_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    pd.DataFrame(report['asset_registry']).to_csv(out/'source_scope_registry.csv',index=False)
    rows=[]
    for domain,value in report['release_gates'].items():
        rows.append({'capability':domain,'release_status':value,
                     'validated_vehicle_failure_detection':False})
    pd.DataFrame(rows).to_csv(out/'release_gates.csv',index=False)
    return report
