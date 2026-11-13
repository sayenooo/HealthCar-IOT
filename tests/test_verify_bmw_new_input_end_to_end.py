"""Synthetic orchestration tests for the eight-trip original-source acceptance command.

No original ZIP is used in GitHub CI and no physical EV science is claimed.
"""
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_bmw_new_input_end_to_end as check


def sample_result(*, trip="TripA01", scored=True, notification=False, value=390.):
    return {
        "identity": {"component": "battery", "source_id": "BMW_PRIMARY_" + trip},
        "task": "voltage_monitoring",
        "physical_failure_probability": None,
        "scope": {"fully_integrated": False},
        "status": "available" if scored else "unavailable",
        "decision": {"review": bool(notification), "notification": bool(notification)},
        "observation": {"value": value},
        "prediction": {"value": value - 1 if scored else None},
    }


def reference(trip="TripA01", *, scored=True, notification=False):
    return pd.DataFrame([{
        "trip_id": trip, "status": "scored" if scored else "warmup",
        "review": bool(notification), "notification": bool(notification),
        "expected_voltage_v": 389. if scored else float("nan"),
        "voltage_v": 390.,
    }])


def test_compare_exact_current_result_to_archived_saved_reference():
    row = check.compare_new_results(
        reference(scored=True, notification=True), "TripA01",
        [sample_result(notification=True)],
    )
    assert row["scored"] == 1 and row["windows"] == 1
    assert row["notifications"] == 1 and row["max_absolute_reference_prediction_difference_v"] == 0.


@pytest.mark.parametrize("mutate,expected", [
    (lambda x: x["prediction"].update(value=123.), "prediction mismatch"),
    (lambda x: x["identity"].update(source_id="BMW_PRIMARY_TripA03"), "API contract"),
    (lambda x: x["scope"].update(fully_integrated=True), "API contract"),
    (lambda x: x.update(physical_failure_probability=.1), "API contract"),
    (lambda x: x["decision"].update(notification=True), "review/notification mismatch"),
    (lambda x: x["observation"].update(value=999), "observed voltage changed"),
    (lambda x: x.update(status="unavailable"), "status mismatch"),
])
def test_comparison_refuses_misleading_success(mutate, expected):
    actual = sample_result()
    mutate(actual)
    with pytest.raises(check.EndToEndError, match=expected):
        check.compare_new_results(reference(), "TripA01", [actual])


def test_missing_source_package_fails_before_allocating_evidence(tmp_path):
    archive = tmp_path / "bad-original.zip"
    archive.write_bytes(b"not approved")
    with pytest.raises(check.EndToEndError, match="frozen complete-archive"):
        check.run_bmw_acceptance(archive, tmp_path / "should_not_exist")
    assert not (tmp_path / "should_not_exist").exists()


def test_all_eight_original_trip_dispatch_and_success_receipt(monkeypatch, tmp_path):
    """The wrapper executes two new CLI entry points per frozen original trip."""
    archive = tmp_path / "original.zip"
    archive.write_bytes(b"synthetic original; NOT a trusted archive")
    monkeypatch.setattr(check, "digest", lambda path: check.EXPECTED_ZIP_SHA
                        if Path(path) == archive else
                        hashlib.sha256(Path(path).read_bytes()).hexdigest())
    synthetic_reference = pd.DataFrame([
        dict(trip_id=trip, status="warmup", review=False, notification=False,
             expected_voltage_v=float("nan"), voltage_v=390.)
        for trip in check.BMW
    ])
    monkeypatch.setattr(check, "load_reference", lambda path: synthetic_reference)
    commands = []

    def pretend_real_steps(command, logfile):
        commands.append(command)
        assert command[0] == sys.executable
        if command[1].endswith("prepare_bmw_verified_input.py"):
            assert "--trip" in command
            Path(command[command.index("--output-dir") + 1]).mkdir()
            return
        assert command[1].endswith("run_bmw_new_input.py")
        assert "--verify-original-raw-windows" in command
        target = Path(command[command.index("--output-dir") + 1])
        target.mkdir()
        trip = target.name.split("_")[0]
        record = sample_result(trip=trip, scored=False)
        encoded = json.dumps(record) + "\n"
        # Hash exact emitted JSONL bytes, independent of Windows CRLF defaults.
        (target / "battery_new_input_results.jsonl").write_bytes(encoded.encode("utf-8"))
        (target / "summary.json").write_text(json.dumps({
            "status": "passed", "input_means_raw_sample_provenance_verified": True,
            "raw_source_window_audit": {"matched_submitted_windows": 1},
            "records": 1, "g5_full_acceptance": False,
            "runtime_results_sha256": hashlib.sha256(encoded.encode()).hexdigest(),
        }))

    monkeypatch.setattr(check, "run_step", pretend_real_steps)
    report = check.run_bmw_acceptance(archive, tmp_path / "original_output")
    assert report["status"] == "passed"
    assert report["g5_full_acceptance"] is False
    assert report["g6_independent_ev_acceptance"] is False
    assert report["original_trips"] == 8
    assert report["complete_verified_10s_windows"] == 8
    assert report["scored_predictions_compared"] == 0
    assert len(commands) == 16
    assert not report["do_not_consume"]
    assert json.loads((tmp_path / "original_output" / "summary.json").read_text()) == report


def test_failure_after_creating_output_never_marks_pass(monkeypatch, tmp_path):
    archive = tmp_path / "original.zip"
    archive.write_bytes(b"synthetic")
    monkeypatch.setattr(check, "digest", lambda path: check.EXPECTED_ZIP_SHA)
    monkeypatch.setattr(check, "load_reference", lambda path: pd.DataFrame())
    def fail_step(command, logfile):
        raise check.EndToEndError("synthetic model failure")
    monkeypatch.setattr(check, "run_step", fail_step)
    out = tmp_path / "failed_output"
    result = check.run_bmw_acceptance(archive, out)
    assert result["status"] == "failed"
    assert result["do_not_consume"] is True
    assert json.loads((out / "summary.json").read_text())["do_not_consume"] is True
