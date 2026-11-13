"""Only synthetic EV summary fixtures: verify frozen-runtime source gating."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_1114ev_frozen_battery_admission import (
    BMW_REQUIREMENTS, NASA_HISTORY_REQUIREMENTS,
    summarize_contract,
)
from benchmark_1114ev_dq_proxy import verify_publisher_blob


def synthetic_ev_summaries():
    return [{
        "vehicle_id": "V0001",
        "analysis_subgroup": "MEB_96S",
        "avg_pack_v": "390.0",
        "avg_soc": "45.0",
        "avg_speed": "22",
        "avg_temp": "20.0",
        "data_months": "4",
        "dq_median": "18.0",
        "n_dq_profiles": "7",
        "bms_soh": "",
    }, {
        "vehicle_id": "V0002",
        "analysis_subgroup": "EV6_platform",
        "avg_pack_v": "340.0",
        "avg_soc": "62.0",
        "avg_speed": "15",
        "avg_temp": "10.0",
        "data_months": "2",
        "dq_median": "",
        "n_dq_profiles": "0",
        "bms_soh": "96.3",
    }]


def test_source_averages_never_considered_bmw_source_completed_windows():
    report = summarize_contract(synthetic_ev_summaries())
    voltage = report["battery_voltage_monitoring"]
    assert report["physical_ev_summaries_inspected"] == 2
    assert report["physical_ev_unique_ids_verified"] == 2
    assert voltage["physical_evs_admitted"] == 0
    assert voltage["status"] == "BLOCKED_SOURCE_IDENTITY_AND_WINDOW_CONTRACT"
    assert voltage["source_averages_are_not_completed_window_signals"] is True
    assert voltage["real_completed_10s_windows_available"] is False
    assert voltage["frozen_model_scored"] is False
    assert set(voltage["missing_required_column_names"]) == set(BMW_REQUIREMENTS)
    assert report["potentially_confusing_non_equivalent_fields"]["avg_temp"].endswith(
        "source avg_temp is ambient temperature"
    )


def test_partial_dq_proxy_is_not_nasa_lab_discharge_capacity():
    report = summarize_contract(synthetic_ev_summaries())
    lab = report["battery_lab_soh_forecast"]
    assert set(lab["missing_required_column_names"]) == set(NASA_HISTORY_REQUIREMENTS)
    assert lab["physical_evs_admitted"] == 0
    assert lab["road_ev_summaries_are_not_lab_cells"] is True
    assert lab["repeated_real_discharge_cycles_available"] is False
    assert lab["independently_measured_discharge_capacity_available"] is False
    assert report["available_publisher_partial_dq_proxy_rows"] == 1
    assert report["publisher_bms_soh_available_rows"] == 1
    assert report["reference_capacity_measured_independently"] is False
    assert report["battery_g6_accepted"] is False


def test_adapter_unavailable_has_no_made_up_risk_or_identity_export():
    report = summarize_contract(synthetic_ev_summaries())
    event = report["shared_result_api_unavailable_contract"]
    assert event["schema_version"] == "healthcar.component_result.v1"
    assert event["status"] == "unavailable"
    assert event["reason"] == "missing_input"
    assert event["model_name"] is None
    assert event["prediction_value"] is None
    assert event["physical_failure_probability"] is None
    assert event["repair_or_review_flag"] is False
    assert event["notification_flag"] is False
    assert event["as_of"] is None
    assert event["asset_identity_exported"] is False
    serialized = json.dumps(report)
    assert "V0001" not in serialized
    assert "V0002" not in serialized


def test_no_project_runtime_scoring_even_if_source_fake_columns_match_names():
    # A source that merely invents column labels still lacks verified BMW
    # trip IDs, 100-sample 10s windows, source clock and trusted model binding.
    rows = synthetic_ev_summaries()
    for r in rows:
        r.update({key: "0" for key in BMW_REQUIREMENTS})
        r.update({key: "0" for key in NASA_HISTORY_REQUIREMENTS})
    report = summarize_contract(rows)
    assert report["battery_voltage_monitoring"]["missing_required_column_names"] == []
    assert report["battery_lab_soh_forecast"]["missing_required_column_names"] == []
    assert report["battery_voltage_monitoring"]["strict_source_identity_verified"] is False
    assert report["battery_lab_soh_forecast"]["repeated_real_discharge_cycles_available"] is False
    assert report["external_healthcar_frozen_model_scored"] is False
    assert report["battery_g6_accepted"] is False


def test_missing_or_duplicate_physical_ev_aggregates_fail_closed():
    x = synthetic_ev_summaries()
    x[1]["vehicle_id"] = x[0]["vehicle_id"]
    with pytest.raises(ValueError, match="IDs are missing/duplicated"):
        summarize_contract(x)
    x = synthetic_ev_summaries()
    del x[1]["avg_soc"]
    with pytest.raises(ValueError, match="inconsistent public source columns"):
        summarize_contract(x)


def test_original_source_gate_requires_existing_pinned_publisher_git_blob():
    with pytest.raises(ValueError, match="publisher Git blob"):
        verify_publisher_blob(b"vehicle_id,analysis_subgroup\nV0001,MEB_96S\n")
