"""Fail-closed source-result stream writer tests (no private EV data)."""
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.g5_streaming import JsonlStream, StreamIntegrityError


def test_320_streamed_results_count_sha_and_bytes(tmp_path):
    output=tmp_path/'source.jsonl'
    with JsonlStream(output) as writer:
        for i in range(320):
            writer.write({'source':'CUP2_00305','result':i,'scored':i%2==0})
        proof=writer.finish(320)
    raw=output.read_bytes()
    assert len(raw.splitlines())==320
    assert proof=={'sha256':hashlib.sha256(raw).hexdigest(),
                   'count':320,'bytes':len(raw)}
    assert not (tmp_path/'source.jsonl.partial').exists()
    assert json.loads(raw.splitlines()[0])['result']==0


def test_incomplete_stream_is_not_accepted(tmp_path):
    output=tmp_path/'result.jsonl'
    with pytest.raises(StreamIntegrityError,match='incomplete source results'):
        with JsonlStream(output) as writer:
            writer.write({'value':1})
            writer.finish(2)
    assert not output.exists()
    assert (tmp_path/'result.jsonl.partial').exists()


def test_frozen_model_fault_never_promotes_partial(tmp_path):
    output=tmp_path/'result.jsonl'
    with pytest.raises(RuntimeError,match='injected'):
        with JsonlStream(output) as writer:
            writer.write({'value':1})
            raise RuntimeError('injected model failure')
    assert not output.exists()


def test_existing_partial_is_never_overwritten(tmp_path):
    output=tmp_path/'result.jsonl'
    (tmp_path/'result.jsonl.partial').write_text('incomplete')
    with pytest.raises(StreamIntegrityError,match='must be unused'):
        JsonlStream(output)


def test_nonfinite_output_is_rejected(tmp_path):
    output=tmp_path/'result.jsonl'
    with pytest.raises(ValueError):
        with JsonlStream(output) as writer:
            writer.write({'prediction':float('nan')})
    assert not output.exists()
