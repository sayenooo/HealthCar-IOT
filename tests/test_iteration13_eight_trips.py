"""Integrity, provenance, and leakage tests for 8 real BMW i3 trips."""
import sys
from pathlib import Path
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_iteration13_cross_trip import (
    loading, decode_new, SOURCE_INFO, PRIOR_PROVENANCE, DATA,
    splits, calibrate_regime_thresholds, apply_regime_thresholds,
    past_only_shift_guard, cooldown_notifications, count_episodes,
    fit_models, model_predict,
)

@pytest.fixture(scope='module')
def df(): return loading()


def test_all_sources_and_integrity(df):
    assert len(df)==563
    assert df.trip_id.nunique()==8
    assert sum(x['source_rows'] for x in SOURCE_INFO.values())+sum(x['source_rows'] for x in PRIOR_PROVENANCE.values())==55843
    for name,p in SOURCE_INFO.items():
        assert len(decode_new(DATA/f'{name}.pack36'))==p['n_windows']


def test_real_sensor_ranges(df):
    assert df[['speed_kmh','voltage_v','current_a','battery_temp_c','soc_pct','accel_mps2']].notna().all().all()
    assert df.current_a.min()<0 and df.current_a.max()>0
    assert np.allclose(df.power_kw,-df.voltage_v*df.current_a/1000)
    assert df.aggregation.isin(['direct_10s_quantized','mean_of_prior_quantized_5s']).all()


@pytest.mark.parametrize('name',['TripA01','TripA13','TripA18','TripA24'])
def test_transferred_new_source_hashes(name):
    assert len(decode_new(DATA/f'{name}.pack36'))==SOURCE_INFO[name]['n_windows']


@pytest.mark.parametrize('heldout',['TripA01','TripA03','TripA04','TripA13','TripA14','TripA17','TripA18','TripA24'])
def test_leave_trip_out_chronology(df,heldout):
    tr,ca,te=splits(df,heldout)
    assert heldout not in tr.trip_id.unique()
    assert heldout not in ca.trip_id.unique()
    assert set(te.trip_id)=={heldout}
    assert set(tr.index).isdisjoint(ca.index)
    assert set(tr.index).isdisjoint(te.index)
    assert set(ca.index).isdisjoint(te.index)
    for name in tr.trip_id.unique():
        assert tr.loc[tr.trip_id==name,'time_s'].max()<ca.loc[ca.trip_id==name,'time_s'].min()


def test_thresholds_unchanged_by_test_changes(df):
    tr,ca,te=splits(df,'TripA04')
    models=fit_models(tr)
    pc=model_predict(models['Ridge'],ca,tr)
    t1=calibrate_regime_thresholds(ca,np.abs(ca.power_kw.to_numpy()-pc))
    mutate=df.copy()
    mutate.loc[mutate.trip_id=='TripA04','power_kw']=1e6
    tr2,ca2,te2=splits(mutate,'TripA04')
    models2=fit_models(tr2)
    pc2=model_predict(models2['Ridge'],ca2,tr2)
    t2=calibrate_regime_thresholds(ca2,np.abs(ca2.power_kw.to_numpy()-pc2))
    assert t1==t2
    assert np.allclose(pc,pc2)


def test_regime_threshold_calibration_only():
    import pandas as pd
    cal=pd.DataFrame({'speed_regime':['stationary']*12+['urban']*12+['fast']*4})
    res=np.array([1.]*12+[3.]*12+[6.]*4)
    t=calibrate_regime_thresholds(cal,res,min_group=12)
    assert t['stationary']==1
    assert t['urban']==3
    assert t['fast']==t['global']
    test=pd.DataFrame({'speed_regime':['stationary','urban','fast']})
    assert apply_regime_thresholds(test,[2,2,7],t).tolist()==[True,False,True]


def test_guard_is_strictly_past_only():
    x=np.array([False]*9+[True]*15+[False]*6)
    a=past_only_shift_guard(x)
    b=x.copy();b[-1]=~b[-1]
    assert np.array_equal(a[:-1],past_only_shift_guard(b)[:-1])
    assert count_episodes(np.array([1,1,0,1,0,1],dtype=bool))==3


def test_cooldown_reduces_message_frequency():
    a=np.ones(20,dtype=bool);shift=np.zeros(20,dtype=bool)
    notices=cooldown_notifications(a,shift,cooldown=6)
    assert np.flatnonzero(notices).tolist()==[0,6,12,18]
    shift[12:]=True
    assert np.flatnonzero(cooldown_notifications(a,shift,6)).tolist()==[0,6]


def test_corrupted_pack_cannot_pass_checksum(tmp_path):
    path=tmp_path/'TripA13.pack36'
    path.write_text((DATA/'TripA13.pack36').read_text().replace('30p','30q',1),encoding='utf-8')
    with pytest.raises(ValueError,match='corrupted'):
        decode_new(path)


def test_source_provenance_unchanged():
    assert SOURCE_INFO['TripA01']['blob_sha']=='f03f283b51ab4bbdf6980f2d27eebd8251b0ed54'
    assert PRIOR_PROVENANCE['TripA04']['n_windows']==83
