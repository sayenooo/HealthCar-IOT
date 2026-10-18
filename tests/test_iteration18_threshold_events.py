"""Regression tests for laboratory SOH early-warning research."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.soh_threshold_events import (load_capacity,load_frozen_forecasts,
        issue_alerts,first_passage_cycles,evaluate_issued,run_threshold_study)

CAP=ROOT/'data/processed/nasa_capacity.csv'
PRED=ROOT/'results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv'

@pytest.fixture(scope='module')
def base():
    return load_capacity(CAP),load_frozen_forecasts(PRED)


def test_lab_cycles_are_unique_and_sorted(base):
    cells,_=base
    assert len(cells)==636
    assert cells.groupby('battery_id').size().to_dict()=={'B0005':168,'B0006':168,'B0007':168,'B0018':132}
    assert not cells.duplicated(['battery_id','discharge_index']).any()


def test_first_passage_oracle_only_for_scoring(base):
    x,_=base
    a=first_passage_cycles(x)
    got=a[a.threshold_pct==80].set_index('heldout_cell').first_breach_cycle.to_dict()
    assert got=={'B0005':101,'B0006':61,'B0007':124,'B0018':75}


def test_issue_only_uses_current_capacity(base):
    x,p=base
    baseline=issue_alerts(p,x)
    modified=x.copy()
    # A future measurement at cycle 100 must not change decisions at t<100.
    ix=(modified.battery_id=='B0005')&(modified.discharge_index>=100)
    modified.loc[ix,'soh_pct']=12
    updated=issue_alerts(p,modified)
    b=baseline[(baseline.heldout_cell=='B0005')&(baseline.origin_cycle<100)]
    c=updated[(updated.heldout_cell=='B0005')&(updated.origin_cycle<100)]
    for field in ['validation_selected_alert','mean_drift_alert','interval_lower_review_alert','advisory']:
        assert b[field].tolist()==c[field].tolist()


def test_future_ground_truth_column_not_used_by_issuer(base):
    x,p=base
    b=issue_alerts(p,x)
    altered=p.copy()
    altered['true_soh_pct']=-999
    new=issue_alerts(altered,x)
    assert b.equals(new)


def test_no_future_target_used_as_current_measurement(base):
    x,p=base
    shifted=p.iloc[:5].copy()
    shifted['origin_cycle']=9999
    shifted['target_cycle']=shifted.origin_cycle+shifted.horizon
    with pytest.raises(ValueError,match='Missing available-at-issue'):
        issue_alerts(shifted,x)


def test_horizon_integrity(base,tmp_path):
    _,p=base
    bad=p.copy();bad.loc[0,'target_cycle']+=1
    path=tmp_path/'bad.csv';bad.to_csv(path,index=False)
    with pytest.raises(ValueError,match='does not match'):
        load_frozen_forecasts(path)


def test_duplicate_capacity_rejected(base,tmp_path):
    x,_=base
    d=pd.concat([x.iloc[:1],x],ignore_index=True)
    f=tmp_path/'d.csv';d.to_csv(f,index=False)
    with pytest.raises(ValueError,match='duplicate'):
        load_capacity(f)


def test_bad_threshold_rejected(base):
    x,p=base
    with pytest.raises(ValueError,match='Threshold'):
        issue_alerts(p,x,thresholds=(100,))


def test_all_four_real_events_horizon10(base):
    x,p=base
    scored,mt,per_cell,events=evaluate_issued(issue_alerts(p,x),x)
    g=mt[(mt.threshold_pct==80)&(mt.horizon==10)&(mt.policy=='validation_selected')].iloc[0]
    assert (int(g.eligible_forecasts),int(g.positive_origins),int(g.tp),int(g.fp_early_or_outside_horizon),int(g.fn))==(337,40,29,5,11)
    cells=per_cell[(per_cell.threshold_pct==80)&(per_cell.horizon==10)&(per_cell.policy=='validation_selected')]
    assert len(cells)==4 and cells.had_timely_warning.all()
    assert cells.in_horizon_lead_cycles.between(2,10).all()
    assert (scored.origin_cycle<scored.first_breach_cycle).all()


def test_seventy_five_percent_sensitivity(base):
    x,p=base
    _,mt,_,_=evaluate_issued(issue_alerts(p,x),x)
    g=mt[(mt.threshold_pct==75)&(mt.horizon==10)&(mt.policy=='validation_selected')].iloc[0]
    assert (int(g.eligible_forecasts),int(g.positive_origins),int(g.tp),int(g.fp_early_or_outside_horizon),int(g.fn))==(430,39,19,9,20)


def test_persistence_never_warns_before_first_crossing(base):
    x,p=base
    _,metrics,_,_=evaluate_issued(issue_alerts(p,x),x)
    assert (metrics[metrics.policy=='persistence'].tp==0).all()
    assert (metrics[metrics.policy=='persistence'].fn>0).all()


def test_no_censored_near_end_negatives(base):
    x,p=base
    scored,_,_,_=evaluate_issued(issue_alerts(p,x),x)
    assert (scored.target_cycle<=scored.last_observed_cycle).all()


def test_external_output_written_and_provenance(base,tmp_path):
    r=run_threshold_study(CAP,PRED,tmp_path)
    assert set(r)=={'issued','scored','metrics','per_cell','events','provenance'}
    assert (tmp_path/'research_protocol.json').is_file()
    assert r['provenance']['unique_real_events_at_80pct']==4


def test_evaluation_first_passage_changes_but_decision_does_not(base):
    x,p=base
    i=issue_alerts(p,x)
    updated=x.copy()
    # tamper a future B0005 observation: offline evaluation changes,
    # but at every earlier origin the online decision is identical.
    mask=(updated.battery_id=='B0005')&(updated.discharge_index==90)
    updated.loc[mask,'soh_pct']=70
    j=issue_alerts(p,updated)
    earlier=(i.heldout_cell=='B0005')&(i.origin_cycle<90)
    assert i.loc[earlier,'validation_selected_alert'].tolist()==j.loc[earlier,'validation_selected_alert'].tolist()
    first_orig=first_passage_cycles(x)
    first_fake=first_passage_cycles(updated)
    assert int(first_orig.query("heldout_cell == 'B0005' and threshold_pct == 80").first_breach_cycle.iloc[0])==101
    assert int(first_fake.query("heldout_cell == 'B0005' and threshold_pct == 80").first_breach_cycle.iloc[0])==90
