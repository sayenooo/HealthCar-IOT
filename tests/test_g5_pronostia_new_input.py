"""Synthetic PRONOSTIA G5 new-input causal, source and fail-closed checks."""
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_pronostia_new_input as new
import prepare_pronostia_verified_input as prep

BEARING='Bearing1_1'


def source_rows(count=9,*,gap_after=None):
    rows=[]
    for i in range(count):
        t=float(i*10+(20 if gap_after is not None and i>gap_after else 0))
        row=dict(
            bearing_id=BEARING,record_index=i+1,condition_id=1,
            source_file=f'acc_{i+1:05d}.csv',
            source_blob_sha=('a'*39+str((i+1)%10)),elapsed_s=t,
            horizontal_centered_rms=0.5+0.01*i,
            vertical_centered_rms=0.3+0.01*i,
            horizontal_kurtosis=3.0,
            vertical_kurtosis=3.2,
            horizontal_crest_factor=4.0,
            vertical_crest_factor=4.3,
            rpm=1800,force_n=4000,
        )
        rows.append(row)
    return pd.DataFrame(rows)


def bound(tmp_path,monkeypatch,*,count=9,gap_after=None):
    source=source_rows(count,gap_after=gap_after)
    evidence={'results/models/B_fold1.joblib':'f'*64}
    def table(_archive):
        return source,'e'*64,evidence
    monkeypatch.setattr(new,'archived_features',table)
    monkeypatch.setattr(prep,'archived_features',table)
    target=tmp_path/'prepared'
    receipt=prep.prepare(tmp_path/'no_original_model.zip',BEARING,target)
    assert receipt['status']=='passed'
    return target,source


def artifact(archive,fold):
    assert fold==1
    return ({
        'model':None,'selected_model':'persistence',
        'features':new.PronostiaForecastRuntime.__init__.__globals__['FEATURES_B'],
        'radius_log':0.1,'roles':deepcopy(new.CARDS[1]['split'][0]),
    }, 'f'*64)


def test_source_feature_prefix_through_real_stateful_pronostia_runtime(monkeypatch,tmp_path):
    original,_=bound(tmp_path,monkeypatch)
    report=new.run(original/'manifest.json',original/'completed_features.csv',
                   tmp_path/'ignored_original.zip',tmp_path/'scored',
                   model_loader=artifact)
    assert report['status']=='passed' and report['records']==9
    assert (report['available'],report['unavailable'])==(4,5)
    assert report['future_vibration_truth_as_input'] is False
    assert report['raw_waveforms_independently_reprocessed'] is False
    assert report['g5_full_acceptance'] is False
    results=[json.loads(line) for line in
             (tmp_path/'scored/pronostia_new_input_results.jsonl').read_text().splitlines()]
    assert all(r['status']=='unavailable' and
               r['unavailable_reason']=='insufficient_valid_history'
               for r in results[:5])
    assert all(r['status']=='available' for r in results[5:])
    assert all(r['prediction']['value']>0 for r in results[5:])
    assert all(r['physical_failure_probability'] is None for r in results)
    assert all(r['task']=='future_vibration_indicator' for r in results)
    assert all(r['prediction']['horizon']==300 for r in results)
    with pytest.raises(new.MotorNewInputError,match='fresh directory'):
        new.run(original/'manifest.json',original/'completed_features.csv',
                tmp_path/'ignored_original.zip',tmp_path/'scored',model_loader=artifact)


def test_source_time_gap_forces_causal_warmup_again(monkeypatch,tmp_path):
    original,_=bound(tmp_path,monkeypatch,count=12,gap_after=7)
    report=new.run(original/'manifest.json',original/'completed_features.csv',
                   tmp_path/'unused.zip',tmp_path/'out',model_loader=artifact)
    assert report['available']==3 and report['unavailable']==9
    results=[json.loads(x) for x in
             (tmp_path/'out/pronostia_new_input_results.jsonl').read_text().splitlines()]
    assert results[5]['status']=='available'
    assert results[8]['unavailable_reason']=='insufficient_valid_history'


def rewrite_csv_and_rehash(folder,mutator):
    p=folder/'completed_features.csv'
    with p.open(newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f)
        header=list(reader.fieldnames)
        rows=list(reader)
    header,rows=mutator(header,rows)
    s=io.StringIO(newline='')
    writer=csv.DictWriter(s,fieldnames=header,lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
    p.write_text(s.getvalue())
    m=folder/'manifest.json'
    manifest=json.loads(m.read_text())
    manifest['input_sha256']=new.sha(p.read_bytes())
    m.write_text(json.dumps(manifest))
    return m,p


def test_self_rehashed_fabricated_feature_rejected(monkeypatch,tmp_path):
    original,_=bound(tmp_path,monkeypatch)
    def mutate(header,rows):
        rows[6]['horizontal_centered_rms']='1200'
        return header,rows
    m,p=rewrite_csv_and_rehash(original,mutate)
    with pytest.raises(new.MotorNewInputError,match='completed source feature differs'):
        new.run(m,p,tmp_path/'unused.zip',tmp_path/'no_output',model_loader=artifact)
    assert not (tmp_path/'no_output').exists()


@pytest.mark.parametrize('change,match',[
    (lambda h,r:(h+['future_target_rms'],[{**x,'future_target_rms':'100'} for x in r]),
     'label-free'),
    (lambda h,r:(h,r[1:]),'source prefix'),
    (lambda h,r:(h,list(reversed(r))),'source prefix'),
    (lambda h,r:(h,[{**r[0],'source_file':'acc_00099.csv'}]+r[1:]),'source prefix'),
    (lambda h,r:(h,[{**r[0],'source_blob_sha':'0'*40}]+r[1:]),'source prefix'),
    (lambda h,r:(h,[{**r[0],'elapsed_s':'100'}]+r[1:]),'source prefix'),
])
def test_future_label_nonprefix_or_wrong_source_rejected(monkeypatch,tmp_path,change,match):
    folder,_=bound(tmp_path,monkeypatch)
    m,p=rewrite_csv_and_rehash(folder,change)
    with pytest.raises(new.MotorNewInputError,match=match):
        new.run(m,p,tmp_path/'none.zip',tmp_path/'out',model_loader=artifact)


@pytest.mark.parametrize('field,value',[
    ('task','bearing_condition_monitoring'),
    ('heldout_model_fold',2),
    ('horizon_seconds',0),
    ('clock','unix_seconds'),
    ('source_feature_table_sha256','a'*64),
    ('original_motor_package_sha256','a'*64),
    ('frozen_model_member_sha256','b'*64),
    ('bearing_id','Bearing3_2'),
])
def test_manifest_mismatches_fail_closed(monkeypatch,tmp_path,field,value):
    folder,_=bound(tmp_path,monkeypatch)
    m=folder/'manifest.json'
    meta=json.loads(m.read_text());meta[field]=value;m.write_text(json.dumps(meta))
    with pytest.raises(new.MotorNewInputError):
        new.run(m,folder/'completed_features.csv',tmp_path/'unused.zip',
                tmp_path/'blocked',model_loader=artifact)
    assert not (tmp_path/'blocked').exists()


def test_model_digest_mismatch_blocks_result(monkeypatch,tmp_path):
    folder,_=bound(tmp_path,monkeypatch)
    def wrong_artifact(*args):
        a,_=artifact(*args)
        return a,'0'*64
    with pytest.raises(new.MotorNewInputError,match='SHA-256 differs'):
        new.run(folder/'manifest.json',folder/'completed_features.csv',
                tmp_path/'unused.zip',tmp_path/'out',model_loader=wrong_artifact)
    assert not (tmp_path/'out').exists()


def test_actual_original_zip_required_before_joblib(tmp_path):
    invalid=tmp_path/'untrusted.zip';invalid.write_bytes(b'not trusted')
    with pytest.raises(new.MotorNewInputError,match='original Motor ZIP SHA-256 mismatch'):
        new.original_model(invalid,1)
