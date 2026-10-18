"""Research release must fail closed on cross-asset claims or tampering."""
import json
import shutil
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import pytest
import pandas as pd
from healthcar.research_release import (
    ASSETS_BY_ID, UnsupportedResearchClaim, authorize_research_claim,
    audit_research_results, save_audit,
)

ROOT = Path(__file__).resolve().parents[1]


def test_real_frozen_outputs_audit_reconciles_all_four_experiments():
    report = audit_research_results(ROOT)
    b=report['data_evidence']['bmw']
    assert b['road_ev_trips']==8 and b['derived_windows']==563
    assert b['review_flags']==55 and b['notifications']==24
    assert 2.5 < b['mae_kw'] < 2.6
    assert len(report['data_evidence']['nasa'])==3
    assert sum(r['forecast_origins'] for r in report['data_evidence']['nasa'])==1784
    assert len(report['data_evidence']['calce'])==3
    assert sum(r['forecast_origins'] for r in report['data_evidence']['calce'])==16800
    assert report['data_evidence']['nasa_lab_threshold_80pct_h10']['mean_drift']['window_true_positives']==31
    assert len(report['file_sha256'])==8


@pytest.mark.parametrize('capability', ['vehicle_failure_probability','repair_decision','fleet_soh_prediction'])
@pytest.mark.parametrize('asset', list(ASSETS_BY_ID))
def test_all_unvalidated_product_claims_rejected(asset,capability):
    with pytest.raises(UnsupportedResearchClaim):
        authorize_research_claim(asset,capability)


@pytest.mark.parametrize('asset,capability', [
    ('BMW_I3_EIGHT_DRIVING_TRIPS','operating_pattern_review'),
    ('TESLA_MODEL3_SHORT_TRIP','operating_pattern_review'),
    ('BOLT_STATIONARY_PACK','operating_pattern_review'),
    ('NASA_CAPACITY_AGING','capacity_forecast'),
    ('NASA_CAPACITY_AGING','lab_threshold_research'),
    ('CALCE_EXTERNAL_CS2','capacity_forecast'),
])
def test_research_only_claims_use_null_fault_probabilities(asset,capability):
    d=authorize_research_claim(asset,capability)
    assert d['evidence_level']=='RESEARCH_ONLY'
    assert d['fault_probability'] is None and d['repair_instruction'] is None
    assert d['label_status']!='CONFIRMED_EV_FAILURE'


def test_cross_asset_inference_must_fail():
    with pytest.raises(UnsupportedResearchClaim,match='Cross-asset'):
        authorize_research_claim('NASA_CAPACITY_AGING','capacity_forecast',target_asset_id='BMW_I3_EIGHT_DRIVING_TRIPS')


def test_unrecognized_or_incompatible_asset_fails_closed():
    with pytest.raises(UnsupportedResearchClaim):
        authorize_research_claim('UNKNOWN_EV','operating_pattern_review')
    with pytest.raises(UnsupportedResearchClaim):
        authorize_research_claim('BMW_I3_EIGHT_DRIVING_TRIPS','capacity_forecast')
    with pytest.raises(UnsupportedResearchClaim):
        authorize_research_claim('CALCE_EXTERNAL_CS2','lab_threshold_research')


def test_save_returns_exported_machine_readable_gate_files(tmp_path):
    report=save_audit(ROOT,tmp_path)
    assert (tmp_path/'evidence_audit.json').is_file()
    assert (tmp_path/'source_scope_registry.csv').is_file()
    assert (tmp_path/'release_gates.csv').is_file()
    p=json.loads((tmp_path/'evidence_audit.json').read_text('utf-8'))
    assert p['release_gates']==report['release_gates']
    assert all('RESEARCH_ONLY' in row['release_status'] or row['release_status'].startswith('BLOCKED')
               for _,row in pd.read_csv(tmp_path/'release_gates.csv').iterrows())


def _copy_evidence(tmp_path):
    required=[
        'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS/heldout_monitoring.csv',
        'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS/leave_one_trip_out_metrics.csv',
        'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS/results_summary.json',
        'results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv',
        'results/iteration15/REAL_NASA_UNSEEN_CELL/summary_by_horizon.csv',
        'results/iteration17/EXTERNAL_CALCE_CROSS_LAB/externally_verified_per_cell.csv',
        'results/iteration17/EXTERNAL_CALCE_CROSS_LAB/externally_verified_pooled.csv',
        'results/iteration18/NASA_EARLY_WARNING/eligible_outcomes.csv',
        'results/iteration18/NASA_EARLY_WARNING/threshold_comparison.csv',
    ]
    for rel in required:
        p=tmp_path/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/rel,p)
    return tmp_path


def test_tampering_with_heldout_bmw_power_detected(tmp_path):
    root=_copy_evidence(tmp_path)
    p=root/'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS/heldout_monitoring.csv'
    d=pd.read_csv(p);d.loc[0,'power_kw']+=80;d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='BMW held-out MAE'):
        audit_research_results(root)


def test_tampering_with_nasa_frozen_forecast_detected(tmp_path):
    root=_copy_evidence(tmp_path)
    p=root/'results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv'
    d=pd.read_csv(p);d.loc[d.horizon==10,'selected_pred_soh_pct']+=20;d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='NASA cross-cell MAE'):
        audit_research_results(root)


def test_corrupt_external_aggregate_detected(tmp_path):
    root=_copy_evidence(tmp_path)
    p=root/'results/iteration17/EXTERNAL_CALCE_CROSS_LAB/externally_verified_per_cell.csv'
    d=pd.read_csv(p);d.loc[0,'source_coverage']=0.1;d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='CALCE'):
        audit_research_results(root)


def test_corrupt_laboratory_threshold_metrics_detected(tmp_path):
    root=_copy_evidence(tmp_path)
    p=root/'results/iteration18/NASA_EARLY_WARNING/threshold_comparison.csv'
    d=pd.read_csv(p);d.loc[0,'tp']=99;d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='LAB threshold'):
        audit_research_results(root)
