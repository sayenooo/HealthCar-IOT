"""Synthetic physical vehicle summaries only. No copyrighted raw EV dataset."""
import json
from pathlib import Path
import random
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from benchmark_1114ev_dq_proxy import (
    FEATURES, BLOCKED_FEATURES, RIDGE_ALPHA, FOLDS,
    evaluate, eligibility, training_only_predict, verify_publisher_blob,
)


def sample(n_first=25, n_second=30, n_small=5):
    records = []
    for idx, (g, count) in enumerate([
        ("test_platform_a", n_first),
        ("test_platform_b", n_second),
        ("too_small", n_small),
    ]):
        for i in range(count):
            miles = 1000 + i * 300 + idx * 1000
            # Platform offset, mild usage dependence, and deliberate noise.
            y = 7.0 + 2.2 * idx + miles * 0.00004 + (i % 7) * 0.01
            records.append({
                "vehicle_id": f"V{len(records)+1:04d}",
                "analysis_subgroup": g,
                "manufacturer_group": "TEST",
                "dq_median": str(y),
                "n_dq_profiles": "4",
                "bms_soh": "" if i % 4 == 0 else "96.2",
                "max_mileage": str(miles),
                "avg_soc": str(45 + i % 10),
                "avg_temp": str(10 + i % 8),
                "data_months": "3.0",
                # These are to be ignored by the model.
                "dq_cv": "0.01",
                "kwh_per_soc_median": "0.5",
                "cell_v_std": "2.0",
            })
    return records


def test_fivefold_vehicle_heldout_proxy_only_never_g6_acceptance():
    result = evaluate(sample())
    assert result["status"] == "REAL_EV_SUMMARY_HELDOUT_PARTIAL_DQ_PROXY_ONLY"
    assert result["selected_platforms"] == 2
    assert result["selected_physical_ev_total"] == 55
    assert set(result["platform_results"]) == {"test_platform_a", "test_platform_b"}
    assert result["not_scored_small_source_platforms"]["too_small"]["valid_target_vehicles"] == 5
    for g, details in result["platform_results"].items():
        assert len(details["fold_test_vehicle_counts"]) == 5
        assert sum(details["fold_test_vehicle_counts"]) == details["physical_vehicle_count"]
        assert max(details["fold_test_vehicle_counts"]) - min(details["fold_test_vehicle_counts"]) <= 1
        assert details["fixed_ridge_usage_mae_partial_dq_ah"] >= 0
        assert details["model_is_true_reference_capacity_predictor"] is False
    assert result["target_is_partial_charge_proxy"] is True
    assert result["reference_capacity_measured_independently"] is False
    assert result["original_healthcar_model_scored"] is False
    assert result["future_time_forecast"] is False
    assert result["external_independent_healthcar_passenger_ev_validation"] is False
    assert result["battery_g6_accepted"] is False
    assert result["per_vehicle_predictions_or_raw_rows_exported"] is False
    assert "V0001" not in json.dumps(result)


def test_source_rows_reordering_does_not_change_target_independent_splits():
    rows = sample()
    a = evaluate(rows)
    random.Random(19).shuffle(rows)
    b = evaluate(rows)
    assert a["platform_results"] == b["platform_results"]


def test_bms_soh_and_other_target_derived_inputs_cannot_affect_predictions():
    source = sample()
    original = evaluate(source)
    for row in source:
        row["bms_soh"] = "12.0"
        row["dq_cv"] = "1000000"
        row["kwh_per_soc_median"] = "9999"
        row["cell_v_std"] = "9999"
    altered = evaluate(source)
    assert original["platform_results"] == altered["platform_results"]
    assert set(FEATURES).isdisjoint(BLOCKED_FEATURES)
    assert RIDGE_ALPHA == 10.0 and FOLDS == 5


def test_test_vehicle_label_changes_cannot_change_train_predictions():
    rows = sample(n_first=25,n_second=0,n_small=0)
    train, test = [
        (r["vehicle_id"], float(r["dq_median"]), r) for r in rows[:20]
    ], [
        (r["vehicle_id"], float(r["dq_median"]), r) for r in rows[20:]
    ]
    baseline, ridge = training_only_predict(train, test)
    modified = [(id, y+100, d) for id,y,d in test]
    b2, r2 = training_only_predict(train, modified)
    assert np.allclose(baseline, b2)
    assert np.allclose(ridge, r2)


def test_train_only_imputation_no_failure_with_missing_values():
    rows = sample()
    for r in rows:
        if int(r["vehicle_id"][1:]) % 3 == 0:
            r["max_mileage"] = ""
            r["avg_temp"] = "NaN"
    report = evaluate(rows)
    assert report["selected_platforms"] == 2
    assert report["battery_g6_accepted"] is False


def test_source_unknown_target_and_zero_dq_profile_are_excluded():
    rows = sample()
    rows[0]["dq_median"] = ""
    rows[1]["n_dq_profiles"] = "0"
    rows[2]["dq_median"] = "-2"
    result = eligibility(rows)
    assert result["target_missing_or_invalid"]["test_platform_a"] == 3
    assert len(result["included"]["test_platform_a"]) == 22


def test_duplicate_vehicle_refused_not_counted_as_extra_independent_ev():
    rows = sample()
    rows[1]["vehicle_id"] = rows[0]["vehicle_id"]
    with pytest.raises(ValueError, match="same physical EV"):
        evaluate(rows)


def test_unknown_publisher_bytes_never_accepted_as_original():
    with pytest.raises(ValueError, match="publisher Git blob"):
        verify_publisher_blob(b"vehicle_id,analysis_subgroup\na,b\n")
