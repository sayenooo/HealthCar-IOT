"""Synthetic ZIP tests of original Thermal integrity preflight (no PyArrow)."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import preflight_thermal_original_archive as check


def example_zip(monkeypatch,tmp_path,*,modify=None):
    audit_lines=['asset_id,raw_rows,source_sorted,source_min,source_max,sessions,grid_rows,complete_rows']
    for car,sessions,rows in (
        ('CUP2',463,27109),('CUP3',158,6958),
        ('CUP4',636,34934),('CUP5',426,21578)
    ):
        audit_lines.append(f'{car},1,False,2022-01-01,2023-01-01,{sessions},{rows},0')
    files = {
        'protocol.json':b'{}',
        'data/source_manifest.json':b'[]',
        'data/processed/thermal_grid_10s.parquet':b'PAR1synthetic-original-gridPAR1',
        'results/source_audit.csv':('\n'.join(audit_lines)+'\n').encode(),
        'results/input_quality_log.csv':b'header\n',
        'results/execution_summary.json':json.dumps({
            'all_checks_passed':True,'checks':82,
            'replay':{'events':169208,'quality_rows':36185}
        }).encode(),
        'results/healthcar_thermal_events.jsonl':b'{}\n'*169208,
        'results/healthcar_thermal_quality.jsonl':b'{}\n'*36185,
        'results/healthcar_common_results.jsonl':b'{}\n'*205393,
    }
    files.update({f'data/raw/{vehicle}.parquet':b'PAR1trusted-test-rawPAR1'
                 for vehicle in check.VEHICLES})
    files.update({f'results/models/{vehicle}_h{h}.joblib':b'NOT A REAL MODEL'
                 for vehicle in check.VEHICLES for h in check.HORIZONS})
    if modify is not None:
        modify(files)
    evidence={name:hashlib.sha256(value).hexdigest()
              for name,value in files.items()}
    package=tmp_path/'synthetic-not-original.zip'
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(check.ROOT+'EVIDENCE_SHA256.json',json.dumps(evidence))
        for name,value in files.items():
            z.writestr(check.ROOT+name,value)
    monkeypatch.setattr(check,'EXPECTED_PACKAGE_SHA',
                        hashlib.sha256(package.read_bytes()).hexdigest())
    monkeypatch.setattr(check,'EXPECTED_GRID_SHA',
                        evidence['data/processed/thermal_grid_10s.parquet'])
    return package


def test_synthetic_archive_all_original_structural_gates(monkeypatch,tmp_path):
    source=example_zip(monkeypatch,tmp_path)
    report=check.audit(source)
    assert report['status']=='passed'
    assert report['verified_member_count']==29
    assert report['original_model_horizon_entries_sha256_verified']==16
    assert report['source_recording_segments_from_pinned_source_audit']==1683
    assert report['archived_common_results_total']==205393
    assert report['original_parquet_decoded'] is False
    assert report['frozen_models_deserialized_or_inferred'] is False
    assert report['five_component_g5_passed'] is False


def test_unpinned_modified_archive_rejected_before_members(monkeypatch,tmp_path):
    source=example_zip(monkeypatch,tmp_path)
    source.write_bytes(source.read_bytes()+b'injected bytes')
    with pytest.raises(check.PreflightError,match='unapproved original Thermal ZIP'):
        check.audit(source)


@pytest.mark.parametrize('target,body,reason',[
    ('data/processed/thermal_grid_10s.parquet',b'not-parquet',
     'invalid Parquet magic'),
    ('results/execution_summary.json',b'{"all_checks_passed":false,"checks":82,"replay":{"events":169208,"quality_rows":36185}}',
     'original frozen research integrity'),
    ('results/healthcar_thermal_events.jsonl',b'{}\n'*169207,
     'original model/quality/common reference stream count'),
])
def test_even_pinned_structural_forgery_is_rejected(
        monkeypatch,tmp_path,target,body,reason):
    package=example_zip(monkeypatch,tmp_path,modify=lambda files:files.update({target:body}))
    with pytest.raises(check.PreflightError,match=reason):
        check.audit(package)


def test_duplicate_archive_member_and_bad_evidence_rejected(monkeypatch,tmp_path):
    source=example_zip(monkeypatch,tmp_path)
    with zipfile.ZipFile(source,'a') as z:
        with pytest.warns(UserWarning,match='Duplicate name'):
            z.writestr(check.ROOT+'results/source_audit.csv',b'malicious override')
    monkeypatch.setattr(check,'EXPECTED_PACKAGE_SHA',
                        hashlib.sha256(source.read_bytes()).hexdigest())
    with pytest.raises(check.PreflightError,match='duplicate member'):
        check.audit(source)
