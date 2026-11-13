"""Synthetic, source-derived tamper tests for the read-only interrupted-run auditor."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'src')]
import audit_bmw_new_input_existing as checker
import run_bmw_new_input as incoming
from healthcar.bmw_raw_windows import git_blob_sha1, RAW_COLUMNS

TRIP='TripA01'


def build_fixture(monkeypatch, tmp_path):
    fields=list(RAW_COLUMNS)
    raw_buffer=io.StringIO(newline='')
    writer=csv.writer(raw_buffer,delimiter=';',lineterminator='\n')
    writer.writerow(fields)
    for j in range(300):
        writer.writerow([f'{j / 10:.1f}', '30', str(390+5*(j//100)), '10','25','70','0','20'])
    raw=raw_buffer.getvalue().encode('latin1')
    blob=git_blob_sha1(raw)
    model=b'blessed-synthetic-model-bytes-but-NOT-a-loadable-joblib'
    modsha=hashlib.sha256(model).hexdigest()
    original=tmp_path/'synthetic.zip'
    with ZipFile(original,'w') as archive:
        archive.writestr(f'HealthCar_Battery/data/raw/{TRIP}.csv',raw)
        archive.writestr(f'HealthCar_Battery/results/models/{TRIP}.joblib',model)
        archive.writestr('HealthCar_Battery/EVIDENCE_SHA256.json',json.dumps({f'results/models/{TRIP}.joblib':modsha}))
    archsha=hashlib.sha256(original.read_bytes()).hexdigest()
    repo=tmp_path/'repo'
    (repo/'components').mkdir(parents=True)
    (repo/'components/research_packages.json').write_text(json.dumps({'packages':{'battery':{'sha256':archsha}}}))
    monkeypatch.setattr(checker,'ROOT',repo)
    monkeypatch.setattr(checker,'EXPECTED_ZIP_SHA',archsha)
    monkeypatch.setattr(checker,'BMW',{TRIP:(blob,300)})
    monkeypatch.setattr(incoming,'ROOT',repo)
    monkeypatch.setattr(incoming,'BMW',{TRIP:(blob,300)})
    base=tmp_path/'run'
    prepared=base/(TRIP+'_source')
    scored=base/(TRIP+'_scored')
    prepared.mkdir(parents=True)
    rows=[]
    for i in range(3):
        rows.append(dict(asset_id=incoming.ASSET_ID,trip_id=TRIP,
                         window_end_s=str((i+1)*10),source_window_sample_count='100',
                         current_a='10',soc_pct='70',battery_temp_c='25',
                         ambient_temp_c='20',speed_kmh='30',accel_mps2='0',
                         voltage_v=str(390+5*i)))
    csvfile=prepared/'completed_windows.csv'
    with csvfile.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(incoming.COLUMNS),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    inputsha=hashlib.sha256(csvfile.read_bytes()).hexdigest()
    manifest=dict(schema_version=incoming.SCHEMA,component='battery',task='voltage_monitoring',
                  asset_id=incoming.ASSET_ID,trip_id=TRIP,time_basis='trip_elapsed_seconds',
                  source_git_blob_sha=blob,source_window_representation='caller_submitted_completed_10s_means',
                  input_sha256=inputsha,original_package_sha256=archsha,units=incoming.UNITS)
    (prepared/'manifest.json').write_text(json.dumps(manifest))
    (prepared/'input_generation_summary.json').write_text(json.dumps({
        'source_lineage_verified':True,'input_csv_sha256':inputsha,
        'original_zip_sha256':archsha,'complete_windows_exported':3}))
    incoming.run_batch(prepared/'manifest.json',csvfile,original,scored,
                       loader=lambda *a:({'bundle':{'name':'persistence'},'thresholds':{'global':2.0}},modsha),
                       verify_raw_windows=True)
    actuals=[json.loads(line) for line in (scored/'battery_new_input_results.jsonl').read_text().splitlines()]
    reference=pd.DataFrame([{'trip_id':TRIP,
                             'status':'scored' if r['status']=='available' else 'warmup',
                             'review':r['decision']['review'],
                             'notification':r['decision']['notification'],
                             'voltage_v':r['observation']['value'],
                             'expected_voltage_v':r['prediction']['value']}
                            for r in actuals])
    monkeypatch.setattr(checker,'load_reference',lambda _:reference)
    return original,base,prepared,scored


def test_exact_eight_trip_auditor_single_synthetic_trip(monkeypatch,tmp_path):
    original,base,_,_=build_fixture(monkeypatch,tmp_path)
    result=checker.audit(original,base)
    assert result['status']=='passed' and result['trips']==1
    assert result['complete_windows']==3 and result['scored_predictions_compared']==2
    assert result['independent_ev_fault_validation'] is False
    assert result['original_wrapper_uninterrupted_execution_proven'] is False


def test_output_tampering_with_self_consistent_hash_cannot_pass(monkeypatch,tmp_path):
    original,base,_,scored=build_fixture(monkeypatch,tmp_path)
    resultpath=scored/'battery_new_input_results.jsonl'
    records=[json.loads(s) for s in resultpath.read_text().splitlines()]
    records[-1]['prediction']['value']=1234.0
    newbytes=''.join(json.dumps(r)+'\n' for r in records).encode()
    resultpath.write_bytes(newbytes)
    summary_path=scored/'summary.json'
    summary=json.loads(summary_path.read_text())
    summary['runtime_results_sha256']=hashlib.sha256(newbytes).hexdigest()
    summary_path.write_text(json.dumps(summary))
    with pytest.raises(checker.EndToEndError,match='prediction mismatch'):
        checker.audit(original,base)


def test_rehashed_but_fabricated_raw_means_cannot_pass(monkeypatch,tmp_path):
    original,base,prepared,scored=build_fixture(monkeypatch,tmp_path)
    csv_path=prepared/'completed_windows.csv'
    contents=csv_path.read_text()
    assert '395' in contents
    csv_path.write_text(contents.replace('395','396',1))
    newsha=hashlib.sha256(csv_path.read_bytes()).hexdigest()
    manifest=prepared/'manifest.json';m=json.loads(manifest.read_text());m['input_sha256']=newsha;manifest.write_text(json.dumps(m))
    report=prepared/'input_generation_summary.json';r=json.loads(report.read_text());r['input_csv_sha256']=newsha;report.write_text(json.dumps(r))
    summary=scored/'summary.json';s=json.loads(summary.read_text());s['source_input_bytes_sha256_verified']=newsha;summary.write_text(json.dumps(s))
    with pytest.raises(ValueError,match='source value differs'):
        checker.audit(original,base)


def test_missing_trip_fails_closed(monkeypatch,tmp_path):
    original,base,_,scored=build_fixture(monkeypatch,tmp_path)
    (scored/'summary.json').unlink()
    with pytest.raises(checker.EndToEndError,match='missing/unsafe local evidence'):
        checker.audit(original,base)
