"""Synthetic orchestration tests for four-CUPRA original-source Thermal runner."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_thermal_sharded_replay as orchestration


def test_one_command_runs_four_exact_source_shards(monkeypatch,tmp_path):
    source=tmp_path/'source'
    source.mkdir()
    calls=[]

    def fake_subprocess(command, **kwargs):
        assert '--asset' in command
        assert '--package-root' in command
        assert kwargs['timeout']==41
        calls.append(command[command.index('--asset')+1])
        return SimpleNamespace(returncode=0)

    def fake_assembler(shards,results,summary):
        assert len(calls)==4
        assert shards.name=='shards'
        return {'status':'passed','counts':{
            'records':362316,'matches':169208,'segments':1683},
            'recording_vehicles':4,
            'assembled_result_sha256':'a'*64}

    report=orchestration.run(
        source,tmp_path/'new',per_asset_timeout=41,
        subprocess_runner=fake_subprocess,assembler=fake_assembler)
    assert report['status']=='passed'
    assert calls==list(orchestration.VEHICLES)
    assert report['full_five_component_g5_passed'] is False
    assert report['thermal_results']==362316
    assert json.loads((tmp_path/'new/summary.json').read_text())==report


def test_second_shard_failure_never_marks_aggregate_success(tmp_path):
    source=tmp_path/'source'
    source.mkdir()
    invoked=[]

    def subprocess_stub(command,**kwargs):
        invoked.append(command[command.index('--asset')+1])
        return SimpleNamespace(returncode=7 if len(invoked)==2 else 0)

    def no_assembly(*args):
        raise AssertionError('assembler must not be called when a shard failed')

    receipt=orchestration.run(
        source,tmp_path/'broken',per_asset_timeout=9,
        subprocess_runner=subprocess_stub,assembler=no_assembly)
    assert receipt['status']=='failed' and receipt['do_not_consume'] is True
    assert len(receipt['stages'])==2
    assert len(invoked)==2
    assert not (tmp_path/'broken/thermal_runtime_results.jsonl').exists()


def test_reject_existing_output_or_invalid_timeout(tmp_path):
    source=tmp_path/'source'
    source.mkdir()
    output=tmp_path/'existing'
    output.mkdir()
    for timeout in (0,-2,1801):
        try:
            orchestration.run(source,tmp_path/'never',per_asset_timeout=timeout)
        except orchestration.ShardedReplayError:
            pass
        else:
            raise AssertionError('bad timeout accepted')
    try:
        orchestration.run(source,output)
    except orchestration.ShardedReplayError:
        pass
    else:
        raise AssertionError('existing destination accepted')
