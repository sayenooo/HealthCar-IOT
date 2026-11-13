"""Regression guard: author/source metadata must not become invented EV labels."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "reports" / "tum_cupra349_identity_gate_20261113" / "summary.json"


def test_cupra349_overlap_with_uds_is_explicitly_unresolved():
    record = json.loads(SUMMARY.read_text(encoding="utf-8"))
    assert record["schema"] == "healthcar.g6.source_identity.v1"
    assert record["physical_vehicle_overlap"] == "UNKNOWN"
    assert record["physical_battery_pack_overlap"] == "UNKNOWN"
    assert record["source_author_crosswalk_received"] is False
    assert record["source_author_contact_sent"] is False
    assert record["decision"].startswith("EXCLUDE_FROM_INDEPENDENT_EV_CLAIMS")
    assert record["battery_g6_accepted"] is False


def test_shared_source_measurements_are_not_physical_ev_health_labels():
    record = json.loads(SUMMARY.read_text(encoding="utf-8"))
    band = record["published_measurement_coverage"]
    assert band["status"] == "ONE_MATCHING_MEASUREMENT_SUPPORT_BIN_ONLY"
    assert band["bms_soc_percent"] == [0, 10]
    assert band["median_pack_probe_temperature_c"] == [21.5, 22.0]
    assert band["charging_current_a"] == [0, 5]
    assert band["id3_original_rows"] == 1265
    assert band["cupra349_original_rows"] == 6691
    assert record["independent_confirmed_fault_free_control"] is False
    assert record["proof_of_independent_holdout"] is False
    assert record["original_healthcar_battery_a_model_scored"] is False


def test_no_private_vehicle_identifiers_or_undisclosed_author_reply():
    record = json.loads(SUMMARY.read_text(encoding="utf-8"))
    keys = str(record).casefold()
    for private_key in ("vin", "registration_number", "license_plate_full",
                        "pack_serial_number", "owner_name", "email_body"):
        assert private_key not in keys
    assert record["source_author_reply_published_with_permission"] is False


def test_only_prior_inspected_uds_aliases_used_in_overlap_review():
    record = json.loads(SUMMARY.read_text(encoding="utf-8"))
    assert set(record["prior_inspected_aliases"]) == {
        "CUP2", "CUP3", "CUP4", "CUP5"
    }
    # Do not assume the published 349 is CUP3 based on suffix similarity.
    assert "CUPRA349" not in record["prior_inspected_aliases"]
