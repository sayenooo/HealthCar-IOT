"""Synthetic Thermal new-input source and temporal contract tests (not EV science)."""
from datetime import datetime,timedelta
import csv
from io import StringIO
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_thermal_new_input as thermal
import prepare_thermal_verified_input as producer
from thermal_runtime import FEATURES  # Frozen model feature schema, not a CLI export

ASSET='CUP2'
SESSION='CUP2_00000'
START=pd.Timestamp('2022-11-21T08:43:20')


def original_grid(n=5):
    data=[]
    for index in range(n):
        now=START+pd.Timedelta(seconds=10*index)
        row={'asset_id':ASSET,'session_id':SESSION,'time':now}
        for name in thermal.CHANNELS:
            row[name]={'temp':35.,'stator':40.,'speed':32.,
                       'ambient':25.,'aux':25.}[name]
            row[name+'_source_time']=now
            row[name+'_age_s']=0.
        data.append(row)
    return pd.DataFrame(data)


def models(_,asset):
    assert asset==ASSET
    bundles={}
    for h in thermal.HORIZONS:
        bundles[h]=dict(
            test_asset=asset,horizon_s=h,features=list(FEATURES),
            name='persistence',model_version='thermal-v1',
            source_commit=thermal.CFG['commit'],
            domain='TUM_CUPRA_Born_observed_coolant_inverter_inlet',
            q90=1.2,
        )
        if h==10:bundles[h]['threshold']=2.0
    return bundles,{str(h):thermal.SOURCES['files_sha256'][
        f'results/models/{asset}_h{h}.joblib'] for h in thermal.HORIZONS}



def test_synthetic_model_bundle_uses_original_frozen_features_when_runtime_mocked(monkeypatch):
    """Replacing the runtime class must not change the frozen feature schema."""
    expected = ['temp', 'slope', 'stator', 'speed', 'ambient',
                'aux', 'air_delta', 'motor_delta']
    assert FEATURES == expected
    monkeypatch.setattr(thermal, 'ThermalSessionRuntime', object)
    bundles, hashes = models(None, ASSET)
    assert set(bundles) == set(thermal.HORIZONS)
    assert all(bundle['features'] == expected for bundle in bundles.values())
    assert set(hashes) == {str(h) for h in thermal.HORIZONS}


def prepare(tmp_path, monkeypatch, *, n=5):
    frame=original_grid(n)
    monkeypatch.setattr(thermal,'verified_grid',lambda x:(frame,'a'*64))
    monkeypatch.setattr(producer,'verified_grid',lambda x:(frame,'a'*64))
    path=tmp_path/'source'
    report=producer.prepare(tmp_path/'fake-original.zip',ASSET,SESSION,path)
    assert report['status']=='passed' and report['exported_chronological_prefix_snapshots']==n
    return path


def test_actual_runtime_four_horizons_and_source_state(monkeypatch,tmp_path):
    folder=prepare(tmp_path,monkeypatch)
    report=thermal.run(folder/'manifest.json',folder/'completed_snapshots.csv',
                       tmp_path/'unused.zip',tmp_path/'scored',model_loader=models)
    assert report['status']=='passed' and report['completed_snapshots']==5
    assert report['normalized_results']==20
    assert 0<report['available']<20 and report['unavailable']>0
    assert report['raw_source_waveforms_or_original_parquet_rebuilt'] is False
    events=[json.loads(x) for x in
            (tmp_path/'scored/thermal_new_input_results.jsonl').read_text().splitlines()]
    assert len(events)==20
    assert all(x['identity']['asset_id']==ASSET and
               x['identity']['source_id']=='TUM_UDS_'+SESSION and
               x['physical_failure_probability'] is None
               for x in events)
    assert set(x['prediction']['horizon'] for x in events)=={0,30,60,120}
    assert all(x['decision']['notification'] is False for x in events if
               x['task']=='coolant_inlet_temperature_forecast')
    assert report['result_jsonl_sha256']==thermal.sha_file(
        tmp_path/'scored/thermal_new_input_results.jsonl')


def rehash(folder,change):
    path=folder/'completed_snapshots.csv'
    with path.open(newline='') as f:
        r=csv.DictReader(f)
        keys=list(r.fieldnames); rows=list(r)
    keys,rows=change(keys,rows)
    buff=StringIO(newline='')
    w=csv.DictWriter(buff,fieldnames=keys,lineterminator='\n')
    w.writeheader();w.writerows(rows)
    path.write_text(buff.getvalue())
    manifest=folder/'manifest.json'
    d=json.loads(manifest.read_text())
    d['input_sha256']=thermal.sha(path.read_bytes())
    manifest.write_text(json.dumps(d))
    return manifest,path


@pytest.mark.parametrize('change,match',[
    (lambda k,r:(k,[{**r[0],'temp':'999'}]+r[1:]),'modified original Thermal completed sensor'),
    (lambda k,r:(k,[{**r[0],'temp_source_time':'2023-11-21T08:43:20'}]+r[1:]),'modified original Thermal source clock'),
    (lambda k,r:(k,r[1:]),'modified original Thermal source clock'),
    (lambda k,r:(k,list(reversed(r))),'modified original Thermal source clock'),
    (lambda k,r:(k+['future_temperature'],[{**x,'future_temperature':'999'} for x in r]),'only approved causal'),
])
def test_modified_source_or_future_target_rejected_even_with_new_sha(
        monkeypatch,tmp_path,change,match):
    folder=prepare(tmp_path,monkeypatch)
    m,p=rehash(folder,change)
    with pytest.raises(thermal.ThermalInputError,match=match):
        thermal.run(m,p,tmp_path/'unused.zip',tmp_path/'out',model_loader=models)
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('field,value',[
    ('asset_id','CUP5'),('session_id','CUP2_00001'),
    ('forecast_horizons_seconds',[10,30,60]),
    ('source_clock','unix_seconds'),
    ('source_grid_sha256','0'*64),
    ('frozen_horizon_model_sha256',{}),
    ('original_package_sha256','f'*64),
])
def test_manifest_binding_rejects_wrong_vehicle_time_model_or_scope(
        monkeypatch,tmp_path,field,value):
    folder=prepare(tmp_path,monkeypatch)
    m=folder/'manifest.json'
    d=json.loads(m.read_text());d[field]=value;m.write_text(json.dumps(d))
    with pytest.raises(thermal.ThermalInputError):
        thermal.run(m,folder/'completed_snapshots.csv',tmp_path/'bad.zip',
                    tmp_path/'out',model_loader=models)
    assert not (tmp_path/'out').exists()


def test_wrong_model_blob_hash_refused_before_output(monkeypatch,tmp_path):
    folder=prepare(tmp_path,monkeypatch)
    def altered(*args):
        bundles,hashes=models(*args)
        hashes['30']='0'*64
        return bundles,hashes
    with pytest.raises(thermal.ThermalInputError,match='model evidence mismatch'):
        thermal.run(folder/'manifest.json',folder/'completed_snapshots.csv',
                    tmp_path/'none.zip',tmp_path/'out',model_loader=altered)


def test_unsafe_zip_does_not_deserialize_joblib(tmp_path):
    bad=tmp_path/'untrusted.zip';bad.write_bytes(b'not an original source archive')
    with pytest.raises(thermal.ThermalInputError,match='unapproved original Thermal archive'):
        thermal.original_models(bad,'CUP2')


def test_interrupted_thermal_model_never_promotes_partial_as_pass(monkeypatch,tmp_path):
    folder=prepare(tmp_path,monkeypatch)
    actual_runtime=thermal.ThermalSessionRuntime

    class FailingAfterFirstSnapshot:
        def __init__(self, **kwargs):
            self.original=actual_runtime(**kwargs)
            self.steps=0

        def step(self,row):
            self.steps+=1
            if self.steps==2:
                raise RuntimeError('injected frozen model failure')
            return self.original.step(row)

    monkeypatch.setattr(thermal,'ThermalSessionRuntime',FailingAfterFirstSnapshot)
    destination=tmp_path/'cut_short'
    with pytest.raises(thermal.ThermalInputError,match='no accepted summary'):
        thermal.run(folder/'manifest.json',
                    folder/'completed_snapshots.csv',tmp_path/'unused.zip',
                    destination,model_loader=models)
    assert (destination/'thermal_new_input_results.jsonl.partial').exists()
    assert not (destination/'thermal_new_input_results.jsonl').exists()
    assert not (destination/'summary.json').exists()
    failure=json.loads((destination/'failure.json').read_text())
    assert failure['status']=='failed' and failure['do_not_consume'] is True


def test_stream_length_and_byte_count_attested(monkeypatch,tmp_path):
    folder=prepare(tmp_path,monkeypatch,n=8)
    destination=tmp_path/'full'
    report=thermal.run(folder/'manifest.json',
                       folder/'completed_snapshots.csv',tmp_path/'unused.zip',
                       destination,model_loader=models)
    full=destination/'thermal_new_input_results.jsonl'
    assert report['normalized_results']==32
    assert len(full.read_bytes().splitlines())==32
    assert report['result_jsonl_sha256']==thermal.sha_file(full)
    assert report['result_jsonl_bytes']==full.stat().st_size
    assert report['output_streamed_atomically_after_full_count_verified'] is True
    assert not (destination/'thermal_new_input_results.jsonl.partial').exists()
