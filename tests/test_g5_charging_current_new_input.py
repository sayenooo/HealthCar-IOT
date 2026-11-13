"""Synthetic original-source Charging current input checks, never a new EV cohort."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'src'),
              str(ROOT/'components/charging/scripts')]
import charging_current_source as source
import prepare_charging_current_verified_input as producer
import run_charging_current_new_input as scorer
from charging_runtime import ChargingCurrentRuntime, protocol_hash, F

TRIAL='cf63023d81cb5eab'


def fake_source():
    rows=[]
    for n in range(8):
        t=round(0.9+0.1*n,9)
        rows.append({
            'trial_id':TRIAL,'time_s':t,
            'current':0.2*n,
            'current_age_s':0.001,
            'current_source_s':t-0.001,
            'voltage':413.75,
            'voltage_age_s':0.001,
            'voltage_source_s':t-0.001,
        })
    return pd.DataFrame(rows)


def fixture(tmp_path,monkeypatch):
    grid=fake_source()
    monkeypatch.setattr(source,'approved_grid',lambda archive:(grid,source.GRID_SHA))
    monkeypatch.setattr(producer,'approved_grid',lambda archive:(grid,source.GRID_SHA))
    monkeypatch.setattr(scorer,'approved_grid',lambda archive:(grid,source.GRID_SHA))
    d=tmp_path/'prepared'
    report=producer.prepare(tmp_path/'ignored-original.zip',TRIAL,d)
    assert report['status']=='passed'
    return d


def frozen_model(archive,fold):
    assert fold==source.SOURCES['trials'][TRIAL]['fold']
    bundle={
        'fold':fold, 'features':F, 'name':'persistence',
        'protocol_sha256':protocol_hash('monitoring_protocol.json'),
        'q90_a':0.2,'threshold_a':0.5,
    }
    return bundle,source.SOURCES['files_sha256'][
        f'results/monitoring/models/fold{fold}.joblib']


def test_source_traces_into_real_charging_current_runtime(monkeypatch,tmp_path):
    folder=fixture(tmp_path,monkeypatch)
    dest=tmp_path/'scored'
    result=scorer.run(folder/'manifest.json',folder/'completed_current_voltage.csv',
                      tmp_path/'ignored.zip',dest,model_loader=frozen_model)
    assert result['status']=='passed'
    assert result['completed_snapshots']==8
    assert result['normalized_results']==16
    assert result['available']+result['unavailable']==16
    assert result['g5_full_acceptance'] is False
    assert result['charging_session_technical_risk_included'] is False
    stream=dest/'charging_current_results.jsonl'
    events=[json.loads(line) for line in stream.read_text().splitlines()]
    assert [x['task'] for x in events[::2]]==['charging_current_response_monitoring']*8
    assert [x['task'] for x in events[1::2]]==['charging_current_response_expectation']*8
    assert all(x['physical_failure_probability'] is None for x in events)
    assert result['result_jsonl_sha256']==source.file_sha(stream)
    assert result['result_jsonl_bytes']==stream.stat().st_size


def rewrite(folder,modifier):
    path=folder/'completed_current_voltage.csv'
    with path.open(newline='',encoding='utf-8') as f:
        r=csv.DictReader(f)
        names=list(r.fieldnames);data=list(r)
    names,data=modifier(names,data)
    buf=StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=names,lineterminator='\n')
    writer.writeheader();writer.writerows(data)
    path.write_text(buf.getvalue())
    mp=folder/'manifest.json'
    d=json.loads(mp.read_text());d['input_sha256']=source.sha(path.read_bytes())
    mp.write_text(json.dumps(d))
    return mp,path


def test_rehashed_false_source_value_rejected(monkeypatch,tmp_path):
    folder=fixture(tmp_path,monkeypatch)
    def change(names,rows):
        rows[1]['current']='900'
        return names,rows
    m,p=rewrite(folder,change)
    with pytest.raises(source.ChargingSourceError,match='changed original Charging 100ms'):
        scorer.run(m,p,tmp_path/'unused.zip',tmp_path/'out',model_loader=frozen_model)
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('edit,match',[
    (lambda n,r:(n+['future_failure_target'],[{**x,'future_failure_target':'1'} for x in r]),
     'target-free'),
    (lambda n,r:(n,r[1:]),'changed original Charging 100ms'),
    (lambda n,r:(n,list(reversed(r))),'changed original Charging 100ms'),
    (lambda n,r:(n,[{**r[0],'trial_id':'another'}]+r[1:]),'source identity'),
])
def test_no_future_label_cherry_pick_or_wrong_trial(monkeypatch,tmp_path,edit,match):
    folder=fixture(tmp_path,monkeypatch)
    m,p=rewrite(folder,edit)
    with pytest.raises(source.ChargingSourceError,match=match):
        scorer.run(m,p,tmp_path/'unused.zip',tmp_path/'out',model_loader=frozen_model)


@pytest.mark.parametrize('field,value',[
    ('heldout_fold',3),
    ('original_grid_sha256','b'*64),
    ('source_clock','unix_seconds'),
    ('source_id','new_vehicle'),
    ('tasks',['charging_current_response_monitoring']),
    ('original_charging_zip_sha256','f'*64),
])
def test_source_model_clock_scope_tamper_refused(monkeypatch,tmp_path,field,value):
    folder=fixture(tmp_path,monkeypatch)
    manifest=folder/'manifest.json'
    data=json.loads(manifest.read_text())
    data[field]=value
    manifest.write_text(json.dumps(data))
    with pytest.raises(source.ChargingSourceError,match='declaration mismatch'):
        scorer.run(manifest,folder/'completed_current_voltage.csv',
                   tmp_path/'unused.zip',tmp_path/'out',model_loader=frozen_model)


def test_model_hash_or_untrusted_archive_rejected(monkeypatch,tmp_path):
    folder=fixture(tmp_path,monkeypatch)
    def wrong(*args):
        m,_=frozen_model(*args)
        return m,'0'*64
    with pytest.raises(source.ChargingSourceError,match='model digest'):
        scorer.run(folder/'manifest.json',folder/'completed_current_voltage.csv',
                   tmp_path/'unused.zip',tmp_path/'out',model_loader=wrong)
    bad=tmp_path/'corrupt.zip'
    bad.write_bytes(b'untrusted pickle source')
    with pytest.raises(source.ChargingSourceError,match='unapproved complete original'):
        scorer.original_model(bad,source.SOURCES['trials'][TRIAL]['fold'])


def test_pinned_source_decoder_refuses_arbitrary_parquet():
    from read_pinned_charging_grid import decode_pinned_grid
    with pytest.raises(ValueError,match='unapproved original Charging grid'):
        decode_pinned_grid(b'PAR1not-sourcePAR1')
