"""Synthetic Paderborn new-input tests; not a real Motor ZIP scientific run."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_motor_new_input as motor
import prepare_motor_verified_input as producer


def make_row(number=1, t='17.09.2015 19:51:22'):
    row={x:1.0 for x in motor.A_FEATURES}
    row.update(bearing_id='K001',condition_id='N09_M07_F10',
               source_member=f'K001/N09_M07_F10_K001_{number}.mat',
               source_datetime=t)
    return row


def synthetic_bundle(*args):
    return ({
        'roles':motor.CARDS[0]['split'][0], 'branch':'fusion',
        'bundle':{'name':'majority','model':None,'constant':1,'features':motor.A_FEATURES},
        'threshold':0.5,
    },'f'*64)


def fixture(tmp_path, monkeypatch):
    data=[make_row(1),make_row(2,'17.09.2015 19:51:40')]
    source=pd.DataFrame(data)
    def mock_table(archive, evidence=None):
        return source, 'a'*64
    monkeypatch.setattr(motor,'archived_feature_table',mock_table)
    monkeypatch.setattr(producer,'archived_feature_table',mock_table)
    prepared=tmp_path/'prepared'
    receipt=producer.prepare(tmp_path/'original-not-used.zip','K001',prepared)
    assert receipt['status']=='passed'
    return prepared,data


def test_new_paderborn_features_to_real_frozen_runtime(monkeypatch,tmp_path):
    prepared,_=fixture(tmp_path,monkeypatch)
    out=tmp_path/'scored'
    summary=motor.run(prepared/'manifest.json',
                      prepared/'completed_features.csv',tmp_path/'not_used.zip',
                      out,load_model=synthetic_bundle)
    assert summary['status']=='passed' and summary['records']==2
    assert summary['review_records']==2 and summary['research_notifications']==1
    assert summary['raw_waveform_provenance_recomputed'] is False
    assert summary['full_g5_acceptance'] is False
    items=[json.loads(line) for line in
           (out/'motor_new_input_results.jsonl').read_text().splitlines()]
    assert [x['status'] for x in items]==['available','available']
    assert [x['prediction']['value'] for x in items]==['damaged_state','damaged_state']
    assert all(x['physical_failure_probability'] is None for x in items)
    assert summary['runtime_jsonl_sha256']==motor.sha_file(out/'motor_new_input_results.jsonl')
    with pytest.raises(motor.MotorNewInputError,match='output must be new'):
        motor.run(prepared/'manifest.json',prepared/'completed_features.csv',
                  tmp_path/'none.zip',out,load_model=synthetic_bundle)


def test_changed_feature_with_self_recomputed_hash_is_rejected(monkeypatch,tmp_path):
    folder,_=fixture(tmp_path,monkeypatch)
    path=folder/'completed_features.csv'
    lines=path.read_text().splitlines()
    idx=lines[0].split(',').index(motor.A_FEATURES[0])
    record=lines[1].split(',')
    record[idx]='123.0'
    lines[1]=','.join(record)
    path.write_text('\n'.join(lines)+'\n')
    mp=folder/'manifest.json'
    d=json.loads(mp.read_text());d['input_sha256']=motor.sha(path.read_bytes());mp.write_text(json.dumps(d))
    with pytest.raises(motor.MotorNewInputError,match='completed feature differs'):
        motor.run(mp,path,tmp_path/'none.zip',tmp_path/'no_output',load_model=synthetic_bundle)
    assert not (tmp_path/'no_output').exists()


@pytest.mark.parametrize('field,value,match',[
    ('task','future_vibration_indicator','Motor manifest source/fold'),
    ('bearing_id','KA15','Motor manifest source/fold'),
    ('fold',3,'Motor manifest source/fold'),
    ('clock','unix_seconds','Motor manifest source/fold'),
    ('original_motor_zip_sha256','0'*64,'Motor manifest source/fold'),
    ('source_table_sha256','0'*64,'Motor manifest source/fold'),
])
def test_manifest_source_task_model_boundary_fail_closed(monkeypatch,tmp_path,field,value,match):
    folder,_=fixture(tmp_path,monkeypatch)
    manifest=folder/'manifest.json'
    d=json.loads(manifest.read_text());d[field]=value
    manifest.write_text(json.dumps(d))
    with pytest.raises(motor.MotorNewInputError,match=match):
        motor.run(manifest,folder/'completed_features.csv',tmp_path/'none.zip',
                  tmp_path/'out',load_model=synthetic_bundle)
    assert not (tmp_path/'out').exists()


def test_future_label_column_blocked(monkeypatch,tmp_path):
    folder,_=fixture(tmp_path,monkeypatch)
    path=folder/'completed_features.csv'
    data=path.read_text()
    path.write_text(data.replace('\n',',future_failure_label\n',1))
    manifest=folder/'manifest.json'
    j=json.loads(manifest.read_text());j['input_sha256']=motor.sha(path.read_bytes());manifest.write_text(json.dumps(j))
    with pytest.raises(motor.MotorNewInputError,match='exact label-free'):
        motor.run(manifest,path,tmp_path/'none.zip',tmp_path/'out',load_model=synthetic_bundle)


def test_duplicate_or_out_of_order_source_blocks_model(monkeypatch,tmp_path):
    folder,_=fixture(tmp_path,monkeypatch)
    path=folder/'completed_features.csv'
    with path.open(newline='') as fh: rows=list(csv.DictReader(fh))
    rows[1]['source_member']=rows[0]['source_member']
    buffer=StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=motor.COLUMNS)
    writer.writeheader();writer.writerows(rows)
    path.write_text(buffer.getvalue())
    manifest=folder/'manifest.json';j=json.loads(manifest.read_text())
    j['input_sha256']=motor.sha(path.read_bytes());manifest.write_text(json.dumps(j))
    with pytest.raises(motor.MotorNewInputError,match='duplicate/unknown'):
        motor.run(manifest,path,tmp_path/'none.zip',tmp_path/'out',load_model=synthetic_bundle)


def test_bad_model_never_produces_accepted_output(monkeypatch,tmp_path):
    folder,_=fixture(tmp_path,monkeypatch)
    def broken(*args):
        return ({'roles':motor.CARDS[0]['split'][0],
                 'branch':'fusion','bundle':{'name':'not_a_model','features':motor.A_FEATURES},
                 'threshold':0.5},'e'*64)
    with pytest.raises(motor.MotorNewInputError,match='frozen inference failed'):
        motor.run(folder/'manifest.json',folder/'completed_features.csv',
                  tmp_path/'none.zip',tmp_path/'out',load_model=broken)
    assert not (tmp_path/'out').exists()


def test_wrong_source_zip_sha_rejected_before_archive_pickle(tmp_path):
    p=tmp_path/'modified_original.zip';p.write_bytes(b'not trusted')
    with pytest.raises(motor.MotorNewInputError,match='ZIP SHA-256 mismatch'):
        motor.model_bundle(p,1)
