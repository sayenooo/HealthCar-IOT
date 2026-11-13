"""Fail-closed source gate: 1,114-EV cross-sectional summaries != Battery runtime inputs.

This is an actual input-contract comparison, NOT external Battery A/B model
evaluation. Original publisher bytes/schema are pinned by the earlier source
verifier. Raw EV rows, pseudonyms and signals are never exported.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchmark_1114ev_dq_proxy import (
    SOURCE_BLOB_SHA1, SOURCE_COMMIT, SOURCE_URL, read_original_csv, finite_number,
)
from healthcar.component_results import (
    TASKS, SCHEMA_VERSION, unavailable_result,
)


# Provenance-bound, actual CURRENT BMW completed 10 s measurement contract.
BMW_REQUIREMENTS = (
    "asset_id", "trip_id", "window_end_s", "current_a", "soc_pct",
    "battery_temp_c", "ambient_temp_c", "speed_kmh", "accel_mps2", "voltage_v",
)
# Actual NASA LAB measured-discharge history; not a vehicle charging dQ proxy.
NASA_HISTORY_REQUIREMENTS = (
    "battery_id", "discharge_index", "capacity_ah",
)
NASA_FEATURES_REQUIRING_SEQUENCE = (
    "soh_now", "soh_lag_1", "soh_lag_3", "change_1",
    "trailing_slope_5", "trailing_std_5", "cycle_idx",
)

SOURCE_NON_EQUIVALENT_COLUMNS = {
    "avg_pack_v": "voltage_v is completed-window measured voltage, not an average over a vehicle observation period",
    "avg_soc": "soc_pct is completed-window SOC, not an observation-period mean",
    "avg_speed": "speed_kmh is completed-window speed, not an observation-period mean",
    "avg_temp": "battery_temp_c is measured battery temperature; source avg_temp is ambient temperature",
    "dq_median": "capacity_ah requires measured laboratory discharge capacity; source dQ is partial charging-window Ah",
    "bms_soh": "manufacturer BMS-reported SOH is not an independently measured capacity reference",
    "data_months": "observation duration in months is not the 10-second BMW elapsed clock or discharge-cycle index",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def summarize_contract(rows):
    """Only output source-wide counts and unmet input requirements."""
    require(isinstance(rows, list) and bool(rows) and
            all(isinstance(r, dict) for r in rows), "source rows required")
    columns = set(rows[0])
    require(all(set(r) == columns for r in rows),
            "inconsistent public source columns")
    for task, expected_domain in [
        ("voltage_monitoring", "trip_elapsed_seconds"),
        ("lab_soh_forecast", "recorded_discharge_cycle"),
    ]:
        require(task in TASKS and TASKS[task].time_basis == expected_domain,
                "frozen Battery task time-basis changed; review input contract")
    require(TASKS["voltage_monitoring"].asset_type == "road_ev" and
            TASKS["lab_soh_forecast"].asset_type == "laboratory_cell",
            "frozen Battery physical asset types changed; review admission gate")
    require(TASKS["voltage_monitoring"].horizons == (0,) and
            TASKS["lab_soh_forecast"].horizons == (1, 5, 10),
            "frozen Battery task horizon contract changed")

    # Author source exposes period aggregates, and precisely ONE row per
    # anonymized physical EV. Never infer sequential windows/cycles from row order.
    vids = [r.get("vehicle_id") for r in rows]
    require(all(isinstance(v, str) and v.strip() for v in vids)
            and len(set(vids)) == len(rows),
            "source physical EV IDs are missing/duplicated")
    group_counts = Counter(r.get("analysis_subgroup") for r in rows)
    require(all(isinstance(k, str) and k for k in group_counts),
            "missing public source physical platform grouping")

    voltage_missing = sorted(set(BMW_REQUIREMENTS) - columns)
    lab_missing = sorted(set(NASA_HISTORY_REQUIREMENTS) - columns)
    # Source is entirely different from the BMW trip source and NASA lab cells;
    # even superficial column-name matches could NOT remove source mismatch.
    sample = unavailable_result(
        task="voltage_monitoring",
        asset_id=vids[0], source_id="HAN_2026_PUBLIC_EV_AGGREGATES",
        evidence_domain="cross_sectional_one_record_per_road_ev",
        horizon=0, reason="missing_input", as_of=None,
    )
    require(sample["status"] == "unavailable" and
            sample["prediction"]["value"] is None and
            sample["physical_failure_probability"] is None and
            not sample["decision"]["review"] and
            not sample["decision"]["notification"],
            "unavailable adapter unexpectedly returned a positive prediction")
    # Never emit the exemplar public EV pseudonym. This is an adapter contract
    # shape check, not a model execution on that exemplar.
    stub = {
        "schema_version": sample["schema_version"],
        "task": sample["task"],
        "status": sample["status"],
        "reason": sample["unavailable_reason"],
        "model_name": sample["model"]["name"],
        "prediction_value": sample["prediction"]["value"],
        "physical_failure_probability": sample["physical_failure_probability"],
        "repair_or_review_flag": sample["decision"]["review"],
        "notification_flag": sample["decision"]["notification"],
        "as_of": sample["timing"]["as_of"],
        "asset_identity_exported": False,
    }
    bms_available = sum(finite_number(r.get("bms_soh")) is not None for r in rows)
    dq_available = sum(
        finite_number(r.get("dq_median")) is not None and
        finite_number(r.get("n_dq_profiles")) is not None and
        finite_number(r["n_dq_profiles"]) >= 1
        for r in rows
    )
    return {
        "status": "SOURCE_TO_FROZEN_BATTERY_INPUTS_NOT_ADMISSIBLE",
        "source": SOURCE_URL,
        "source_original_author_revision": SOURCE_COMMIT,
        "source_original_git_blob": SOURCE_BLOB_SHA1,
        "physical_ev_summaries_inspected": len(rows),
        "physical_ev_unique_ids_verified": len(set(vids)),
        "public_platform_count": len(group_counts),
        "available_publisher_partial_dq_proxy_rows": dq_available,
        "publisher_bms_soh_available_rows": bms_available,
        "one_row_per_ev_not_time_series": True,
        "battery_voltage_monitoring": {
            "task": "voltage_monitoring",
            "existing_runtime": "components/battery/scripts/battery_runtime.py:BMWVoltageRuntime",
            "contract": "source-bound original BMW i3 10-second windows, 100 samples each",
            "original_frozen_bmw_trip_required": True,
            "strict_source_identity_verified": False,
            "missing_required_column_names": voltage_missing,
            "source_averages_are_not_completed_window_signals": True,
            "real_completed_10s_windows_available": False,
            "model_artifact_source_binding_verified": False,
            "physical_evs_admitted": 0,
            "frozen_model_scored": False,
            "status": "BLOCKED_SOURCE_IDENTITY_AND_WINDOW_CONTRACT",
        },
        "battery_lab_soh_forecast": {
            "task": "lab_soh_forecast",
            "existing_model": "src/healthcar/inference.py:predict_latest",
            "contract": "repeated measured LAB discharge capacities for one cell and a first-cycle reference",
            "missing_required_column_names": lab_missing,
            "history_features_requiring_measured_cycles": list(NASA_FEATURES_REQUIRING_SEQUENCE),
            "road_ev_summaries_are_not_lab_cells": True,
            "independently_measured_discharge_capacity_available": False,
            "repeated_real_discharge_cycles_available": False,
            "physical_evs_admitted": 0,
            "frozen_model_scored": False,
            "status": "BLOCKED_NO_LAB_REFERENCE_CAPACITY_OR_SEQUENCE",
        },
        "field_fault_evaluation": {
            "task": "independent_battery_fault_validation",
            "dated_adjudicated_fault_event_labels_available": False,
            "raw_timestamped_pack_cell_telemetry_available": False,
            "independent_physically_verified_fault_and_normal_cohort_available": False,
            "status": "BLOCKED_MISSING_EVENT_LABELS_AND_ALIGNED_TELEMETRY",
        },
        "potentially_confusing_non_equivalent_fields": {
            k: v for k, v in SOURCE_NON_EQUIVALENT_COLUMNS.items() if k in columns
        },
        "shared_result_api_unavailable_contract": stub,
        "external_healthcar_frozen_model_scored": False,
        "physical_failure_probabilities_produced": 0,
        "reference_capacity_measured_independently": False,
        "battery_g6_accepted": False,
        "next_required_evidence": [
            "original source-specific time-ordered 10-second raw voltage/current/SOC/battery-temp/ambient-temp/speed/acceleration windows",
            "documented vehicle identity, calibrated unit/time conversion and explicit authorization of a frozen BMW model for any new asset",
            "or a true laboratory-cell discharge-capacity cycle history matching the separate SOH source/domain",
            "or an independent field EV cohort with dated adjudicated faults, negative controls, aligned raw data and frozen evaluation",
        ],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    source, out = args.source.resolve(), args.output.resolve()
    if not source.is_file() or source == out or out.exists():
        p.error("original source required; output must be a separate new JSON file")
    try:
        rows, digest = read_original_csv(source)
        report = summarize_contract(rows)
        report["original_source_sha256"] = digest
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        print("Original author CSV verified, source EVs:", len(rows))
        print("BMW 10-second runtime admissible EVs:", 0)
        print("NASA measured-discharge lab runtime admissible EVs:", 0)
        print("G6 scientific acceptance:", False)
        return 0
    except (OSError, ValueError, KeyError, TypeError,
            json.JSONDecodeError) as exc:
        print("BATTERY SOURCE GATE BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
