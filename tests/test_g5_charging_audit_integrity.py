"""Adversarial G5 Charging B audit input and source-fingerprint tests."""
import hashlib
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'src'), str(ROOT/'components/charging/scripts')]
from audit_charging_risk_original_frozen import (
    audit, canonical_event_bytes, digest_record
)


def test_original_zip_symlink_rejected_before_sha_read(tmp_path, monkeypatch):
    actual = tmp_path/'original.zip'
    actual.write_bytes(b'mock archived data')
    link = tmp_path/'linked.zip'
    try:
        link.symlink_to(actual)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1314:
            pytest.skip('Windows user cannot create symlinks')
        raise
    except NotImplementedError:
        pytest.skip('Host cannot create symlinks')
    dst = tmp_path.parent / ('audit_output_' + tmp_path.name + '.json')
    def forbidden(*_a, **_kw):
        raise AssertionError('Original archive hash/ZIP parser must not run')
    monkeypatch.setattr(
        'audit_charging_risk_original_frozen.sha256_file', forbidden
    )
    with pytest.raises(ValueError, match='symlinks are forbidden'):
        audit(link, dst)
    assert not dst.exists()


def test_original_report_symlink_rejected_before_zip_read(tmp_path, monkeypatch):
    fake = tmp_path/'raw.zip'
    fake.write_bytes(b'mock data')
    outside = tmp_path.parent/'report_target.txt'
    output = tmp_path/'result_link.json'
    try:
        output.symlink_to(outside)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1314:
            pytest.skip('Windows user cannot create symlinks')
        raise
    except NotImplementedError:
        pytest.skip('Host cannot create symlinks')
    def forbidden(*_a, **_kw):
        raise AssertionError('Source verification must not execute')
    monkeypatch.setattr(
        'audit_charging_risk_original_frozen.sha256_file', forbidden
    )
    with pytest.raises(ValueError, match='symlinks are forbidden'):
        audit(fake, output)
    assert not outside.exists()


def test_event_canonicalization_independent_of_mapping_key_order():
    a = {'identity': {'post': 'p1', 'row': 1}, 'prediction': {'p': 0.375}}
    b = {'prediction': {'p': 0.375}, 'identity': {'row': 1, 'post': 'p1'}}
    assert canonical_event_bytes(a) == canonical_event_bytes(b)
    assert digest_record(a) == digest_record(b)
    assert digest_record(a) == hashlib.sha256(canonical_event_bytes(a)).hexdigest()


def test_event_fingerprint_detects_subtle_changes_in_risk_or_source():
    normal = {'post': 'p1', 'row': 14, 'risk': 0.375, 'notify': False}
    for changed in [
        {**normal, 'post': 'p2'},
        {**normal, 'risk': 0.37500000001},
        {**normal, 'notify': True},
        {**normal, 'row': 15},
    ]:
        assert digest_record(normal) != digest_record(changed)


def test_stream_hash_is_order_sensitive_and_uses_newlines():
    events = [{'row': 1}, {'row': 2}]
    def stream_digest(rows):
        h = hashlib.sha256()
        for e in rows:
            h.update(canonical_event_bytes(e) + b'\n')
        return h.hexdigest()
    assert stream_digest(events) != stream_digest(events[::-1])
    assert stream_digest(events) != stream_digest(events[:1])
    assert stream_digest(events) == hashlib.sha256(
        b'{"row":1}\n{"row":2}\n').hexdigest()
