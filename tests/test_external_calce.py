"""Iteration 17: external dataset parser, source isolation, delayed feedback."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.external_calce import (
    load_calce, nasa_source_models, make_external_forecasts, evaluate_external)
from healthcar.online_soh_adaptation import run_prequential


def external_fixture(path, shift=0.0):
    # Synthetic TEST FIXTURE, not published CALCE measurements.
    rows=[]
    for name in ('CS2-X','CS2-Y'):
        for cycle in range(1,66):
            cap=1.18-0.0009*(cycle-1)+0.00015*np.sin(cycle/5)
            rows.append({'battery_id':name,'cycle_number':cycle,
                         'discharge_capacity_Ah':cap+shift})
    pd.DataFrame(rows).to_csv(path,index=False)
    return path


def test_load_recovers_asset_and_ordinal_index(tmp_path):
    p=external_fixture(tmp_path/'fixture.csv')
    a,meta=load_calce(p)
    assert len(a)==130 and len(meta['cell_ids'])==2
    assert list(a.groupby('battery_id').discharge_index.max())==[65,65]
    assert 'LAB' not in meta['capacity_column']


def test_source_selection_calibration_are_nasa_only(tmp_path):
    src=nasa_source_models(ROOT/'data/processed/nasa_capacity.csv')
    assert set(src)=={1,5,10}
    assert all(z['calibration_cell']=='B0018' and set(z['fit_cells']).isdisjoint({'B0018'}) for z in src.values())
    assert all(np.isfinite(z['source_radius_pp']) and z['source_radius_pp']>0 for z in src.values())
    a,_=load_calce(external_fixture(tmp_path/'data1.csv'))
    b,_=load_calce(external_fixture(tmp_path/'data2.csv',shift=.005))
    assert set(src)=={1,5,10}
    # Predictions change with data, but fixed radii and fitted source models don't.
    p1=make_external_forecasts(a,src);p2=make_external_forecasts(b,src)
    assert p1.groupby('horizon').size().tolist()==[118,110,100]
    assert np.allclose(p1.model_upper_pct-p1.selected_pred_soh_pct,
                       p2.model_upper_pct-p2.selected_pred_soh_pct)


def test_invalid_external_capacities_rejected(tmp_path):
    p=external_fixture(tmp_path/'bad.csv')
    d=pd.read_csv(p);d.loc[10,'discharge_capacity_Ah']=-1;d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='Invalid capacity'):
        load_calce(p)


def test_duplicate_cycle_rejected(tmp_path):
    p=external_fixture(tmp_path/'bad.csv')
    d=pd.read_csv(p);d.loc[10,'cycle_number']=d.loc[9,'cycle_number'];d.to_csv(p,index=False)
    with pytest.raises(ValueError,match='duplicate'):
        load_calce(p)


def test_lookahead_mutation_cannot_change_earlier_issued_intervals(tmp_path):
    source=nasa_source_models(ROOT/'data/processed/nasa_capacity.csv',horizons=(1,))
    d,_=load_calce(external_fixture(tmp_path/'fixture.csv'))
    p=make_external_forecasts(d,source)
    orig=run_prequential(p)
    changed=p.copy()
    # Synthetic late-disclosed outcome changes only at its target time.
    sub=changed.heldout_cell=='CS2-X'
    late=changed.loc[sub,'target_cycle'].max()
    changed.loc[sub & (changed.target_cycle==late),'true_soh_pct']-=15
    after=run_prequential(changed)
    keep=(orig.heldout_cell=='CS2-X') & (orig.origin_cycle<late)
    cols=['forecast_soh_pct','lower_pct','upper_pct','matured_count']
    pd.testing.assert_frame_equal(orig.loc[keep,cols].reset_index(drop=True),
                                  after.loc[keep,cols].reset_index(drop=True))


def test_end_to_end_fixture_is_not_ever_passed_as_real(tmp_path):
    fixture=external_fixture(tmp_path/'SYNTHETIC_fixture.csv')
    result=evaluate_external(ROOT/'data/processed/nasa_capacity.csv',fixture,tmp_path/'out')
    assert set(result['pooled'].horizon)=={1,5,10}
    assert len(result['per_cell'])==2*3*4
    assert (tmp_path/'out'/'protocol.json').is_file()
    assert all(result['pooled'].n>0)
