from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.cross_cell_soh import (
    evaluate_unseen_cells,partition_fitting_cells,candidate_selection,
    predict,fit,CANDIDATES,HORIZONS,_drift_from_origin)
from healthcar.forecasting import make_samples,load_cells

@pytest.fixture(scope='module')
def originals():
    return load_cells(ROOT/'data/processed/nasa_capacity.csv')

@pytest.fixture(scope='module')
def evaluation(tmp_path_factory):
    return evaluate_unseen_cells(ROOT/'data/processed/nasa_capacity.csv',tmp_path_factory.mktemp('iteration15'))

@pytest.mark.parametrize('h',[1,5,10])
def test_all_cells_are_held_out_once_per_horizon(evaluation,h):
    m=evaluation['metrics'];g=m[m.horizon==h]
    assert g.heldout_cell.nunique()==4
    assert len(g)==4
    assert (g.test_n>100).all()
    assert g.test_model_mae_pp.ge(0).all()
    assert g.test_persistence_mae_pp.ge(0).all()

@pytest.mark.parametrize('h',[1,5,10])
def test_source_disjoint_in_every_outer_fold(evaluation,h):
    p=[x for x in evaluation['protocol']['outer_roles'] if x['horizon']==h]
    assert len(p)==4
    for fold in p:
        assert fold['source_disjoint']
        assert len(set(fold['fit_ids']+[fold['calibration_cell'],fold['heldout_cell']]))==4
        assert fold['test_targets_used_in_fit_tune_calibration'] is False

@pytest.mark.parametrize('h',[1,5,10])
def test_tune_target_cycles_strictly_later_than_fit(originals,h):
    s=make_samples(originals,h)
    a=s[s.battery_id.isin(['B0005','B0006'])]
    tr,tu=partition_fitting_cells(a)
    for ident in ['B0005','B0006']:
        assert tr.loc[tr.battery_id==ident,'target_cycle'].max() < tu.loc[tu.battery_id==ident,'target_cycle'].min()

@pytest.mark.parametrize('h',[1,5,10])
def test_rolling_origin_horizon(originals,h):
    s=make_samples(originals,h)
    assert (s.target_cycle-s.discharge_index==h).all()


def test_calibrated_intervals_have_finite_bounds(evaluation):
    p=evaluation['predictions']
    assert (p.model_lower_pct<=p.model_upper_pct).all()
    assert (p.persistence_lower_pct<=p.persistence_upper_pct).all()
    assert np.isfinite(p[['model_lower_pct','model_upper_pct','persistence_lower_pct','persistence_upper_pct']].values).all()


def test_confidence_is_empirical_not_guaranteed(evaluation):
    data=evaluation['protocol']
    assert data['valid_coverage_guarantee']=='none; time correlation and across-cell distribution shift break exchangeability'
    assert data['fault_labels'] is False
    assert data['ev_pack_maintenance_prediction'] is False
    assert (evaluation['metrics'].model_interval_coverage.between(0,1)).all()


def test_disclaimer_carries_to_forecasts(evaluation):
    assert evaluation['predictions'].provenance.str.contains('lab 18650').all()
    assert evaluation['predictions'].provenance.str.contains('no vehicle failure labels').all()


def test_unseen_asset_mutation_does_not_change_training_selection_calibration(originals,tmp_path):
    """Held-out battery is never a source of training targets or calibration scores."""
    path=tmp_path/'altered.csv'; raw=originals.drop(columns=['soh']).copy()
    mask=(raw.battery_id=='B0018') & (raw.discharge_index>=50)
    raw.loc[mask,'capacity_ah']=raw.loc[mask,'capacity_ah']*0.9
    raw.to_csv(path,index=False)
    original=evaluate_unseen_cells(ROOT/'data/processed/nasa_capacity.csv',tmp_path/'run1',horizons=(5,))
    altered=evaluate_unseen_cells(path,tmp_path/'run2',horizons=(5,))
    idx=['heldout_cell','horizon']
    g1=original['metrics'].set_index(idx).loc[('B0018',5)]
    g2=altered['metrics'].set_index(idx).loc[('B0018',5)]
    assert g1['selected_model']==g2['selected_model']
    assert g1['fit_cells']==g2['fit_cells']
    assert g1['calibration_cell']==g2['calibration_cell']
    c1=original['calibration'].query("heldout_cell=='B0018'")
    c2=altered['calibration'].query("heldout_cell=='B0018'")
    np.testing.assert_allclose(c1['model_radius_pp'],c2['model_radius_pp'])
    np.testing.assert_allclose(c1['persistence_radius_pp'],c2['persistence_radius_pp'])
    t1=original['tuning'].query("heldout_cell=='B0018'").reset_index(drop=True)
    t2=altered['tuning'].query("heldout_cell=='B0018'").reset_index(drop=True)
    pd.testing.assert_frame_equal(t1,t2)
    # predictions whose origin precedes edit should match even if later targets changed
    q1=original['predictions'].query("heldout_cell=='B0018' and origin_cycle < 45")
    q2=altered['predictions'].query("heldout_cell=='B0018' and origin_cycle < 45")
    np.testing.assert_allclose(q1.selected_pred_soh_pct,q2.selected_pred_soh_pct)


def test_selection_does_not_use_calibration_cell(originals):
    h=5;s=make_samples(originals,h)
    fit_source=s[s.battery_id.isin(['B0005','B0006'])].copy()
    selected,scored,tr,tu=candidate_selection(fit_source)
    assert selected in CANDIDATES
    assert set(tr.battery_id)=={'B0005','B0006'}
    assert set(tu.battery_id)=={'B0005','B0006'}
    assert len(scored)==len(CANDIDATES)


def test_mean_drift_never_predicts_growing_soh(originals):
    d=make_samples(originals,5)
    assert np.all(_drift_from_origin(d) <= d.soh_now.to_numpy()+1e-12)


def test_invalid_number_of_batteries_rejected(tmp_path, originals):
    path=tmp_path/'three.csv'
    originals.loc[originals.battery_id!='B0018'].drop(columns=['soh']).to_csv(path,index=False)
    with pytest.raises(ValueError,match='exactly four'):
        evaluate_unseen_cells(path,tmp_path/'out')


def test_invalid_alpha_rejected(originals,tmp_path):
    with pytest.raises(ValueError,match='alpha'):
        evaluate_unseen_cells(ROOT/'data/processed/nasa_capacity.csv',tmp_path/'bad',alpha=1.1)


def test_each_outcome_has_unique_asset_horizon_origin(evaluation):
    p=evaluation['predictions']
    assert not p.duplicated(['horizon','heldout_cell','origin_cycle']).any()
    assert p.target_cycle.gt(p.origin_cycle).all()


def test_macro_and_pooled_mae_consistency(evaluation):
    m=evaluation['metrics'];s=evaluation['summary']
    for r in s.itertuples():
        g=m[m.horizon==r.horizon]
        assert r.test_samples==g.test_n.sum()
        assert np.isclose(r.mean_cell_model_mae_pp,g.test_model_mae_pp.mean())
        assert np.isclose(r.pooled_model_mae_pp,np.average(g.test_model_mae_pp,weights=g.test_n))
        g_pred=evaluation["predictions"].query("horizon == @r.horizon")
        assert np.isclose(r.pooled_drift_mae_pp,np.mean(np.abs(g_pred.true_soh_pct-g_pred.mean_drift_pred_soh_pct)))
