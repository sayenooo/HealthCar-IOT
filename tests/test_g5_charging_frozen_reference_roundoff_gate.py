"""Fail-closed, source-bound Charging floating-roundoff replay tests (stdlib only)."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "components/charging/scripts"))
from session_risk_reference_gate import verify_recomputation, verify_issued_event

RELATIVE = "results/session_risk/healthcar_session_risk_results.jsonl"


def event(estimate=0.4, *, notification=False, as_of="2021-03-01T10:00:00"):
    return {
        "source_id": "anonymous synthetic event", "estimate": estimate,
        "fault_probability": estimate, "notification": notification,
        "review": notification, "as_of": as_of,
        "recommendation": "synthetic advice", "horizon": 30,
    }


def input_files(tmp_path, rows):
    reference = tmp_path / "original.jsonl"
    content = "".join(json.dumps(item, ensure_ascii=False)+"\n" for item in rows).encode()
    reference.write_bytes(content)
    manifest = tmp_path / "runtime_sources.json"
    manifest.write_text(json.dumps({"files_sha256": {
        RELATIVE: hashlib.sha256(content).hexdigest()
    }}))
    return reference, manifest, content


def test_exact_original_reference_preserved(tmp_path):
    rows = [event(0.4), event(0.1, notification=True)]
    ref, man, original = input_files(tmp_path, rows)
    result = verify_recomputation(ref, man, iter(rows), expected_rows=2)
    assert result["reference_rows"] == 2
    assert result["reference_untouched"] is True
    assert result["recomputed_roundoff_rows"] == 0
    assert result["max_numeric_abs_difference"] == 0
    assert result["notifications"] == 1
    assert ref.read_bytes() == original


def test_float_roundoff_at_3e_16_accepted_without_overwriting(tmp_path):
    ref, man, original = input_files(tmp_path, [event(0.4)])
    copy = event(0.4 + 3.3306690738754696e-16)
    result = verify_recomputation(ref, man, [copy], expected_rows=1)
    assert result["recomputed_roundoff_rows"] == 1
    assert result["max_numeric_abs_difference"] <= 1e-12
    assert ref.read_bytes() == original


@pytest.mark.parametrize("bad", [
    event(0.40000001),
    {**event(0.4), "recommendation": "changed meaning"},
    {**event(0.4), "notification": True},
    {**event(0.4), "as_of": "2021-03-02T10:00:00"},
    {**event(0.4), "horizon": 31},
    {k:v for k,v in event(0.4).items() if k != "source_id"},
])
def test_material_changes_always_fail(tmp_path, bad):
    ref, man, original = input_files(tmp_path, [event(0.4)])
    with pytest.raises(ValueError, match="Charging"):
        verify_recomputation(ref, man, [bad], expected_rows=1)
    assert ref.read_bytes() == original


def test_extra_or_missing_rows_fail(tmp_path):
    ref, man, original = input_files(tmp_path, [event(), event()])
    with pytest.raises(ValueError, match="exceed"):
        verify_recomputation(ref, man, [event(), event(), event()], expected_rows=2)
    with pytest.raises(ValueError, match="Unconsumed"):
        verify_recomputation(ref, man, [event()], expected_rows=2)
    assert ref.read_bytes() == original


def test_wrong_original_archive_sha_fail_before_event_generation(tmp_path):
    ref, man, original = input_files(tmp_path, [event()])
    ref.write_bytes(original.replace(b"0.4", b"0.5"))
    called = []
    def produced():
        called.append(True)
        yield event()
    with pytest.raises(ValueError, match="BEFORE"):
        verify_recomputation(ref, man, produced(), expected_rows=1)
    assert called == []


def test_change_during_verification_detected_afterwards(tmp_path):
    ref, man, original = input_files(tmp_path, [event()])
    def produced():
        yield event()
        # Simulate a concurrent or buggy writer after reading the original.
        ref.write_bytes(original + b"\n")
    with pytest.raises(ValueError, match="AFTER|Unconsumed"):
        verify_recomputation(ref, man, produced(), expected_rows=1)


def test_tolerance_cannot_be_relaxed(tmp_path):
    ref, man, _ = input_files(tmp_path, [event()])
    with pytest.raises(ValueError, match="relax"):
        verify_recomputation(ref, man, [event()], expected_rows=1, tolerance=1e-8)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.1, True])
def test_nonfinite_or_invalid_probability_rejected(bad):
    with pytest.raises(ValueError, match="Invalid Charging probability"):
        verify_issued_event(event(), event(bad), line_number=1)


def test_field_order_can_differ_but_values_must_be_exact():
    frozen = event()
    shuffled = dict(reversed(list(frozen.items())))
    assert verify_issued_event(frozen, shuffled, line_number=1) == (False, 0.0)
