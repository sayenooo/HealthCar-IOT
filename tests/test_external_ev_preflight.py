"""No source data, labels or independent EVs; only synthetic claim contracts."""
import copy
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from preflight_external_ev_cohort import SCHEMA, evaluate

SCRIPT = ROOT / "scripts" / "preflight_external_ev_cohort.py"


def claimed_ready(*, source="other_public", partition="other",
                  task="battery_a_fault"):
    return {
        "schema": SCHEMA,
        "candidate": {
            "source_id": source,
            "partition": partition,
        },
        "task": task,
        "claims": {
            "data_access": "full_test_cohort_inspected",
            "license": "reviewed_permitted",
            "domain": "passenger_ev",
            "physical_ev_ids": "individually_linked",
            "physical_pack_ids": "individually_linked",
            "development_overlap": "excluded_with_evidence",
            "clock": "verified_causal",
            "measured_inputs": "verified_mapped",
            "derived_inputs": "measured_vs_model_output_separated",
            "label_provenance": (
                "adjudicated_dated_fault" if task == "battery_a_fault"
                else "independent_reference_capacity"
            ),
            "fault_event_dates": "verified_dated",
            "negative_controls": "comparable_verified",
            "capacity_reference": "method_and_units_verified",
            "target_horizon": "frozen_before_holdout",
        },
    }


def codes(result):
    return {row["code"] for row in result["blockers"]}


def test_all_green_self_report_is_still_not_scientific_acceptance():
    got = evaluate(claimed_ready())
    assert got["status"] == "REQUIRES_INDEPENDENT_REVIEW"
    assert got["blockers"] == []
    assert got["source_evidence_independently_verified_by_this_tool"] is False
    assert got["eligible_for_automatic_external_test"] is False
    assert got["independent_ev_acceptance"] is False
    assert got["model_evaluation_performed"] is False
    assert "candidate_token" not in got
    assert "private_candidate_id" not in got


@pytest.mark.parametrize(("source", "partition", "blocked_code"), [
    ("cao_zenodo_10656500", "DTI", "KNOWN_SOURCE_EXPOSURE_DTI"),
    ("cao_zenodo_10656500", "all", "KNOWN_SOURCE_EXPOSURE_DTI"),
    ("evbattery_figshare_23301881", "battery_dataset3",
     "REPORTED_NC2023_BRAND2_OVERLAP"),
    ("evbattery_figshare_23301881", "all",
     "REPORTED_NC2023_BRAND2_OVERLAP"),
    ("changan_ivst", "one_ev_sample", "SINGLE_EV_SAMPLE"),
])
def test_known_source_exposures_cannot_be_overridden_by_manual_claims(
        source, partition, blocked_code):
    got = evaluate(claimed_ready(source=source, partition=partition))
    assert got["status"] == "BLOCKED"
    assert blocked_code in codes(got)
    assert got["independent_ev_acceptance"] is False


def test_source_not_passenger_ev_is_blocked():
    v = claimed_ready(source="xie_zenodo_18328701", partition="pilot")
    v["claims"]["domain"] = "swappable_pack"
    got = evaluate(v)
    assert "NOT_CONFIRMED_PASSENGER_EV" in codes(got)
    assert got["status"] == "BLOCKED"


def test_cao_qas_unreviewed_contract_cannot_be_scored():
    v = claimed_ready(source="cao_zenodo_10656500", partition="QAS")
    v["claims"].update(data_access="metadata_only", clock="absent",
                       measured_inputs="unknown", derived_inputs="unknown",
                       physical_ev_ids="unknown",
                       physical_pack_ids="unknown",
                       development_overlap="unknown",
                       label_provenance="vehicle_binary",
                       fault_event_dates="absent",
                       negative_controls="unknown")
    got = evaluate(v)
    wanted = {
        "TEST_COHORT_NOT_INSPECTED", "SOURCE_CLOCK_UNVERIFIED",
        "MEASUREMENT_CONTRACT_UNVERIFIED", "DERIVED_FEATURE_LEAKAGE_RISK",
        "EV_IDENTITY_UNKNOWN", "PACK_IDENTITY_UNKNOWN",
        "DEV_OVERLAP_NOT_EXCLUDED", "FAULT_LABEL_NOT_ADJUDICATED",
        "FAULT_EVENT_TIME_UNVERIFIED", "NEGATIVE_CONTROLS_UNVERIFIED",
    }
    assert wanted.issubset(codes(got))
    assert got["status"] == "BLOCKED"


def test_capacity_target_needs_measured_reference_not_soc():
    v = claimed_ready(task="battery_b_capacity")
    v["claims"]["label_provenance"] = "vehicle_binary"
    v["claims"]["capacity_reference"] = "unknown"
    got = evaluate(v)
    assert "SOH_LABEL_NOT_MEASURED" in codes(got)
    assert "CAPACITY_REFERENCE_UNVERIFIED" in codes(got)
    assert "FAULT_EVENT_TIME_UNVERIFIED" not in codes(got)


def test_true_capacity_claim_only_requests_review():
    got = evaluate(claimed_ready(task="battery_b_capacity"))
    assert got["status"] == "REQUIRES_INDEPENDENT_REVIEW"
    assert got["independent_ev_acceptance"] is False


@pytest.mark.parametrize(("key", "bad"), [
    ("clock", "30s"),
    ("physical_ev_ids", True),
    ("label_provenance", "invented_fault"),
    ("data_access", 123),
    ("development_overlap", "likely"),
])
def test_unknown_states_refused(key, bad):
    v = claimed_ready()
    v["claims"][key] = bad
    with pytest.raises(ValueError, match=key):
        evaluate(v)


def test_unknown_fields_and_task_are_rejected():
    v = claimed_ready()
    v["claims"]["auto_pass"] = True
    with pytest.raises(ValueError):
        evaluate(v)
    v = claimed_ready()
    v["task"] = "motor_field_transfer"
    with pytest.raises(ValueError):
        evaluate(v)
    v = claimed_ready()
    v["candidate"]["source_id"] = "PRIVATE_VIN_DO_NOT_PUBLISH_123"
    with pytest.raises(ValueError):
        evaluate(v)
    v = claimed_ready()
    v["candidate"]["private_candidate_id"] = "EXAMPLE_SECRET_VIN"
    with pytest.raises(ValueError, match="never include VINs"):
        evaluate(v)
    v = claimed_ready(source="cao_zenodo_10656500", partition="other")
    with pytest.raises(ValueError, match="source-partition"):
        evaluate(v)


def test_cli_nonidentifying_report_preserves_private_claims(tmp_path):
    original = tmp_path / "private_claims.json"
    out = tmp_path / "public_gate.json"
    original.write_text(json.dumps(claimed_ready()))
    original_before = original.read_bytes()
    result = subprocess.run([
        sys.executable, str(SCRIPT), "--claims", str(original),
        "--output", str(out),
    ], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    got = json.loads(out.read_text())
    assert got["status"] == "REQUIRES_INDEPENDENT_REVIEW"
    assert "candidate_token" not in out.read_text()
    assert "private_candidate_id" not in out.read_text()
    assert original.read_bytes() == original_before


def test_cli_overwrite_and_missing_input_refused(tmp_path):
    original = tmp_path / "claims.json"
    original.write_text(json.dumps(claimed_ready()))
    existing = tmp_path / "existing.json"
    existing.write_text("KEEP")
    for claims, output in [(original, existing), (original, original),
                           (tmp_path / "missing.json", tmp_path / "new.json")]:
        proc = subprocess.run([
            sys.executable, str(SCRIPT), "--claims", str(claims),
            "--output", str(output),
        ], text=True, capture_output=True)
        assert proc.returncode != 0
    assert existing.read_text() == "KEEP"
    assert json.loads(original.read_text())["schema"] == SCHEMA


def test_cli_oversized_claims_refused_without_report(tmp_path):
    original = tmp_path / "claims.json"
    out = tmp_path / "out.json"
    original.write_text(json.dumps(claimed_ready()) + " " * 66000)
    proc = subprocess.run([
        sys.executable, str(SCRIPT), "--claims", str(original),
        "--output", str(out),
    ], text=True, capture_output=True)
    assert proc.returncode == 1
    assert not out.exists()


def test_checked_in_dti_example_stays_blocked_and_nonidentifying(tmp_path):
    sample = ROOT / "examples" / "g6" / "cao_dti_metadata_claims.json"
    output = tmp_path / "dti_report.json"
    result = subprocess.run([
        sys.executable, str(SCRIPT), "--claims", str(sample), "--output", str(output),
    ], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    assert report["status"] == "BLOCKED"
    assert "KNOWN_SOURCE_EXPOSURE_DTI" in codes(report)
    assert "FAULT_EVENT_TIME_UNVERIFIED" in codes(report)
    assert report["independent_ev_acceptance"] is False
    assert "candidate_token" not in output.read_text()
    assert "private_candidate_id" not in output.read_text()
