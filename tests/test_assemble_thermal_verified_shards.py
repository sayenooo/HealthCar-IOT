"""Synthetic four-vehicle Thermal shard aggregation tests, not original EV data."""
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import assemble_thermal_verified_shards as mod


def four_source_shards(monkeypatch,tmp_path):
    sizes={'CUP2':(2,1),'CUP3':(2,1),'CUP4':(1,1),'CUP5':(1,1)}
    monkeypatch.setattr(mod,'VEHICLES',sizes)
    monkeypatch.setattr(mod,'TOTAL_SNAPSHOTS',6)
    monkeypatch.setattr(mod,'TOTAL_SEGMENTS',4)
    monkeypatch.setattr(mod,'TOTAL_RECORDS',24)
    monkeypatch.setattr(mod,'EXPECTED_REFERENCES',4)
    monkeypatch.setattr(mod,'EXPECTED_QUALITY',2)
    monkeypatch.setattr(mod,'REFERENCE_BY_ASSET',{c:1 for c in sizes})
    monkeypatch.setattr(mod,'QUALITY_BY_ASSET',{c:int(c in ('CUP2','CUP3')) for c in sizes})
    root=tmp_path/'shards'
    root.mkdir()
    for asset,(n,sessions) in sizes.items():
        results=[{
            'identity':{'asset_id':asset,'source_id':'TUM_UDS_'+asset+'_00000'},
            'scope':{'fully_integrated':False},
            'physical_failure_probability':None,
            'status':'available' if i%2==0 else 'unavailable',
            'decision':{'notification':False},
        } for i in range(4*n)]
        encoded=''.join(json.dumps(x)+'\n' for x in results).encode('utf-8')
        (root/(asset+'.results.jsonl')).write_bytes(encoded)
        bad=int(asset in ('CUP2','CUP3'))
        report={
            'all_passed':True,
            'all_available_references_match':True,
            'all_causal_feature_quality_states_match':True,
            'selected_asset':asset,'physical_vehicles':1,
            'input_snapshots':n,'recording_segments':sessions,
            'available_reference_records':1,
            'legacy_input_quality_records':bad,
            'source_sha256':{
                'data/processed/thermal_grid_10s.parquet':mod.GRID_SHA},
            'runtime_sha256':hashlib.sha256(encoded).hexdigest(),
            'numeric_atol':1e-9,
            'runtime_counts':{
                'records':len(results),'reference_matches':1,
                'available':len(results)//2,'unavailable':len(results)//2,
                'notifications':0,'input_ok':n-bad,
                'input_insufficient_data':bad},
        }
        (root/(asset+'.summary.json')).write_text(json.dumps(report))
    return root


def test_four_verified_shards_combine_only_after_count_and_hash_checks(monkeypatch,tmp_path):
    root=four_source_shards(monkeypatch,tmp_path)
    receipt=mod.assemble(root,tmp_path/'merged.jsonl',tmp_path/'receipt.json')
    data=(tmp_path/'merged.jsonl').read_bytes()
    assert receipt['status']=='passed'
    assert len(data.splitlines())==24
    assert receipt['counts']['matches']==4
    assert receipt['assembled_result_sha256']==hashlib.sha256(data).hexdigest()
    assert receipt['full_five_component_g5_passed'] is False


def test_missing_shard_cannot_promote_partial_or_report_success(monkeypatch,tmp_path):
    root=four_source_shards(monkeypatch,tmp_path)
    (root/'CUP5.results.jsonl').unlink()
    with pytest.raises(mod.AssemblyError,match='missing unmodified'):
        mod.assemble(root,tmp_path/'merged.jsonl',tmp_path/'receipt.json')
    assert not (tmp_path/'merged.jsonl').exists()
    assert not (tmp_path/'receipt.json').exists()


def test_rehashed_malicious_source_identity_is_still_rejected(monkeypatch,tmp_path):
    root=four_source_shards(monkeypatch,tmp_path)
    stream=root/'CUP2.results.jsonl'
    stream.write_text(stream.read_text().replace(
        'TUM_UDS_CUP2_00000','TUM_UDS_CUP3_00000'))
    manifest=root/'CUP2.summary.json'
    report=json.loads(manifest.read_text())
    report['runtime_sha256']=hashlib.sha256(stream.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(report))
    with pytest.raises(mod.AssemblyError,match='source/result identity'):
        mod.assemble(root,tmp_path/'merged.jsonl',tmp_path/'receipt.json')
    assert not (tmp_path/'merged.jsonl').exists()


def test_corrupt_result_stream_cannot_get_pass(monkeypatch,tmp_path):
    root=four_source_shards(monkeypatch,tmp_path)
    stream=root/'CUP2.results.jsonl'
    stream.write_bytes(stream.read_bytes()+b'forged\n')
    with pytest.raises((mod.AssemblyError,ValueError,KeyError)):
        mod.assemble(root,tmp_path/'merged.jsonl',tmp_path/'receipt.json')
    assert not (tmp_path/'merged.jsonl').exists()
