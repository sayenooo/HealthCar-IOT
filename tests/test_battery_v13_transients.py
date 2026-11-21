import io
import json
from pathlib import Path
import pickle
import sys
import tarfile

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import battery_v13_transients as t
import experiment_battery_v13_transients as e


def test_runs_are_contiguous_and_reset():
    mask = [[1,1,0,1,1,1,0], [0,0,0,0,0,0,0], [1,1,1,1,1,1,1]]
    np.testing.assert_array_equal(t.longest_runs(mask), [3,0,7])


def arrays():
    car = np.arange(1, 7)
    spread = np.ones((6,128,2))
    spread[4,10:22,:] = 4
    spread[5,::2,:] = 2
    return car, spread


def test_transient_duration_and_fraction_are_exact():
    c, x = arrays(); b = t.TransientFeatures(c, x, c)
    f, limits = b.features({1,2,3,4})
    np.testing.assert_array_equal(limits, [1,1])
    assert f.shape == (6,22)
    assert f[4,t.NAMES.index('voltage_spread__point_exceed_fraction')] == pytest.approx(12/128)
    assert f[4,t.NAMES.index('voltage_spread__run_max_fraction')] == pytest.approx(12/128)
    assert f[5,t.NAMES.index('voltage_spread__run_max_fraction')] == pytest.approx(1/128)


def test_nonfit_extremes_do_not_change_limits_or_fit_features():
    c, x = arrays(); f1, limits1 = t.TransientFeatures(c,x,c).features({1,2,3,4})
    x[4:] = 1e9
    f2, limits2 = t.TransientFeatures(c,x,c).features({1,2,3,4})
    np.testing.assert_array_equal(limits1,limits2)
    np.testing.assert_array_equal(f1[:4],f2[:4])


def test_normal_vehicle_weights_ignore_snippet_count():
    car=np.array([1]*100+[2,3,4,5]);x=np.ones((104,128,2));x[:100]=100
    _, limits=t.TransientFeatures(car,x,[1,2,3,4,5]).features({1,2,3,4})
    np.testing.assert_array_equal(limits,[1,1])


@pytest.mark.parametrize('normal', [{1,2,3}, {1,2,3,999}])
def test_invalid_fit_membership_rejected(normal):
    c,x=arrays()
    with pytest.raises(ValueError,match='normal FIT'):
        t.TransientFeatures(c,x,c).features(normal)


def archive(tmp_path, monkeypatch):
    p=tmp_path/'source.tar.gz'
    a=np.zeros((128,8));a[:,7]=np.arange(128);a[:,3]=3;a[:,4]=2;a[:,5]=20;a[:,6]=19
    b=a.copy();b[:,0]=99
    bad=a.copy();bad[:,3]=1
    records={'column.pkl':t.CHANNELS, 'a.pkl':(a,{'car':1}), 'b.pkl':(a,{'car':2}),
             'c.pkl':(b,{'car':1}), 'd.pkl':(b+np.array([1,0,0,0,0,0,0,0]),{'car':2}),
             'bad.pkl':(bad,{'car':1})}
    with tarfile.open(p,'w:gz') as tar:
        for name,obj in records.items():
            data=pickle.dumps(obj);info=tarfile.TarInfo(name);info.size=len(data)
            tar.addfile(info,io.BytesIO(data))
    monkeypatch.setitem(t.ARCHIVES,'brand2',t.sha(p))
    return p


def test_extraction_qc_removes_cross_vehicle_duplicates(tmp_path,monkeypatch):
    p=archive(tmp_path,monkeypatch);cache=tmp_path/'cache'
    meta=t.extract('brand2',p,cache,[1,2])
    assert meta['qc']['raw']==5
    assert meta['qc']['inverted_extrema']==1
    assert meta['qc']['cross_vehicle_duplicates_removed']==2
    assert meta['qc']['clean']==2
    car,spread,_=t.load_cache(cache,'brand2',[1,2])
    assert set(car)=={1,2} and spread.shape==(2,128,2)


def test_cache_change_rejected(tmp_path,monkeypatch):
    p=archive(tmp_path,monkeypatch);cache=tmp_path/'cache';t.extract('brand2',p,cache,[1,2])
    with (cache/'spread.npy').open('ab') as f:f.write(b'changed')
    with pytest.raises(ValueError,match='bytes changed'):
        t.load_cache(cache,'brand2',[1,2])


def test_missing_ev_aborts_without_cache(tmp_path,monkeypatch):
    p=archive(tmp_path,monkeypatch);cache=tmp_path/'cache'
    with pytest.raises(ValueError,match='coverage'):
        t.extract('brand2',p,cache,[1,2,3])
    assert not cache.exists()


def test_original_hash_checked_before_decode(tmp_path,monkeypatch):
    p=tmp_path/'bad';p.write_bytes(b'bad')
    monkeypatch.setattr(t,'load',lambda _:pytest.fail('Unverified archive decoded'))
    with pytest.raises(ValueError,match='archive hash'):
        t.extract('brand2',p,tmp_path/'cache',[1])


def test_evaluate_passes_only_fit_normals_to_limits(monkeypatch):
    data=pd.DataFrame({'car':range(20),'label':[0]*8+[1]*3+[0]*9})
    fit=data.iloc[:11];cal=data.iloc[11:19];val=data.iloc[19:]
    # Use nine normal calibration EVs by moving one FIT normal to calibration.
    fit=data.iloc[1:11];cal=data.iloc[[0]+list(range(11,19))]
    class Builder:
        def features(self, ids):
            assert ids==set(range(1,8))
            return np.ones((20,22)),np.array([1,1])
    class Model:
        def fit(self,x,y):
            assert len(x)==len(fit) and list(y)==list(fit.label)
            return self
        def predict_proba(self,x):
            return np.tile([.7,.3],(len(x),1))
    monkeypatch.setattr(e,'estimator',lambda _:Model())
    rows,cs,_=e.evaluate(data,np.ones((20,324)),Builder(),fit,cal,val)
    assert len(rows)==6 and len(cs)==54


def test_overlap_is_rejected():
    d=pd.DataFrame({'car':[1,2],'label':[0,1]})
    with pytest.raises(ValueError,match='leakage'):
        e.check_groups(dict(fit=d,calibration=d.iloc[:1],evaluation=d.iloc[1:]))


def test_existing_output_preserved(tmp_path):
    with pytest.raises(ValueError,match='existing output'):
        e.run(tmp_path,tmp_path,tmp_path)


def test_actual_protocol_hashes():
    e.verify(json.loads(e.PROTOCOL.read_text()))
