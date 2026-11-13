"""Synthetic Inverter new-input tests: one source/session, two frozen tasks."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_inverter_new_input as inverter
import prepare_inverter_verified_input as prepare

DEVICE='Device2'
SESSION='Device2  1'
SOURCE=next(x for x in inverter.SOURCES['sessions']
            if x['device_id']==DEVICE and x['session_id']==SESSION)


def source_rows():
    result=[]
    for n in range(4):
        r={
            'device_id':DEVICE,'session_id':SESSION,
            'source_member':SOURCE['source_member'],
            'capture_index':n,'epoch':SOURCE['start_epoch']+n*10,
            'setting_epoch':SOURCE['start_epoch'],
            'switching_capture':True,'vce_on_median':1.05+n*0.01,
        }
        r.update({k:1.0 for k in inverter.FEATURES_A})
        result.append(r)
    return pd.DataFrame(result)


def fake_original(monkeypatch,frame):
    monkeypatch.setattr(inverter,'original_cohort',
                        lambda path:(frame,'c'*64))
    monkeypatch.setattr(prepare,'original_cohort',
                        lambda path:(frame,'c'*64))


def source_input(tmp_path,monkeypatch):
    fake_original(monkeypatch,source_rows())
    path=tmp_path/'input'
    report=prepare.prepare(tmp_path/'ignored.zip',DEVICE,SESSION,path)
    assert report['status']=='passed'
    return path


def frozen_artifact(path,fold):
    assert fold==1
    role=next(x for x in inverter.SOURCES['roles'] if x['fold']==fold)
    return ({
        'fold':fold,'roles':role,
        'features_A':inverter.FEATURES_A,
        'features_B':inverter.SOURCES['features_B'],
        'protocol_sha256':inverter.SOURCES['files_sha256']['results/models/execution_protocol.json'],
        'episode_policy':'single',
        'selected_A':{'task':'A','name':'median','model':None,
                      'constant':1.0,'features':inverter.FEATURES_A},
        'selected_B':{'task':'B','name':'persistence','model':None,
                      'features':inverter.SOURCES['features_B']},
        'q_A':0.1,'q_B':0.1,
    }, inverter.SOURCES['files_sha256']['results/models/inverter_fold1.joblib'])


def test_completed_source_captures_score_both_tasks(monkeypatch,tmp_path):
    folder=source_input(tmp_path,monkeypatch)
    summary=inverter.run(folder/'manifest.json',folder/'completed_captures.csv',
                         tmp_path/'not_used.zip',tmp_path/'out',
                         model_loader=frozen_artifact)
    assert summary['status']=='passed' and summary['records']==4 and summary['results']==8
    assert summary['both_tasks_source_session_atomic'] is True
    assert summary['raw_waveform_features_recomputed'] is False
    assert summary['g5_full_acceptance'] is False
    results=[json.loads(x) for x in
             (tmp_path/'out/inverter_new_input_results.jsonl').read_text().splitlines()]
    assert len(results)==8
    assert all(x['task']=='conditional_vce_monitoring' and x['status']=='available'
               for x in results[::2])
    assert [x['status'] for x in results[1::2]]==[
        'unavailable','unavailable','available','available']
    assert all(x['physical_failure_probability'] is None for x in results)
    assert summary['result_jsonl_sha256']==inverter.file_sha(
        tmp_path/'out/inverter_new_input_results.jsonl')


def revise_csv_and_hash(folder,edit):
    path=folder/'completed_captures.csv'
    with path.open(newline='',encoding='utf-8') as stream:
        reader=csv.DictReader(stream)
        cols=list(reader.fieldnames)
        rows=list(reader)
    cols,rows=edit(cols,rows)
    buffer=StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=cols,lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    path.write_bytes(buffer.getvalue().encode('utf-8'))
    manifest=folder/'manifest.json'
    data=json.loads(manifest.read_text())
    data['input_csv_sha256']=inverter.sha(path.read_bytes())
    manifest.write_text(json.dumps(data))
    return manifest,path


def test_rehashed_changed_feature_is_still_blocked(monkeypatch,tmp_path):
    folder=source_input(tmp_path,monkeypatch)
    def change(cols,rows):
        rows[1]['vce_on_median']='1000.0'
        return cols,rows
    manifest,path=revise_csv_and_hash(folder,change)
    with pytest.raises(inverter.InverterNewInputError,match='modified historical IGBT feature'):
        inverter.run(manifest,path,tmp_path/'none.zip',tmp_path/'out',
                     model_loader=frozen_artifact)
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('edit,match',[
    (lambda c,r:(c+['future_vce_target'],[{**x,'future_vce_target':'0'} for x in r]),
     'exactly approved'),
    (lambda c,r:(c,r[1:]),'modified historical IGBT feature/clock'),
    (lambda c,r:(c,list(reversed(r))),'modified historical IGBT feature/clock'),
    (lambda c,r:(c,[{**r[0],'switching_capture':'False'}]+r[1:]),'switching-capture'),
])
def test_no_future_targets_or_cherry_picked_source(monkeypatch,tmp_path,edit,match):
    folder=source_input(tmp_path,monkeypatch)
    manifest,path=revise_csv_and_hash(folder,edit)
    with pytest.raises(inverter.InverterNewInputError,match=match):
        inverter.run(manifest,path,tmp_path/'none.zip',tmp_path/'out',
                     model_loader=frozen_artifact)


@pytest.mark.parametrize('field,value',[
    ('tasks',['future_vce_indicator']),
    ('device_id','Device3'),
    ('session_id','not-original'),
    ('fold',3),
    ('clock','unix_epoch'),
    ('source_cohort_sha256','0'*64),
    ('frozen_model_member_sha256','1'*64),
    ('source_start_epoch',0),
])
def test_manifest_source_and_model_mismatch_rejected(monkeypatch,tmp_path,field,value):
    folder=source_input(tmp_path,monkeypatch)
    manifest=folder/'manifest.json'
    info=json.loads(manifest.read_text())
    info[field]=value
    manifest.write_text(json.dumps(info))
    with pytest.raises(inverter.InverterNewInputError):
        inverter.run(manifest,folder/'completed_captures.csv',
                     tmp_path/'none.zip',tmp_path/'out',model_loader=frozen_artifact)
    assert not (tmp_path/'out').exists()


def test_wrong_model_hash_never_writes_success(monkeypatch,tmp_path):
    folder=source_input(tmp_path,monkeypatch)
    def bad(*args):
        a,_=frozen_artifact(*args)
        return a,'a'*64
    with pytest.raises(inverter.InverterNewInputError,match='frozen model differs'):
        inverter.run(folder/'manifest.json',folder/'completed_captures.csv',
                     tmp_path/'none.zip',tmp_path/'out',model_loader=bad)
    assert not (tmp_path/'out').exists()


def test_untrusted_original_zip_never_loads_pickle(tmp_path):
    fake=tmp_path/'unknown.zip'
    fake.write_bytes(b'an arbitrary model attack')
    with pytest.raises(inverter.InverterNewInputError,match='original Inverter ZIP SHA-256'):
        inverter.original_model(fake,1)
