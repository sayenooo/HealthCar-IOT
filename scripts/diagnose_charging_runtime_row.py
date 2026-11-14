"""Read-only forensic for a *single* failed Charging runtime result.

This does not change any model, frozen source, event, report, or threshold.
It compares the frozen original reference against both model probabilities
and reconstructed runtime feature vectors, reporting only redacted numeric
differences. It is diagnostic only, not G5 acceptance.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "components/charging/scripts"),
                 str(ROOT / "scripts")]
from verify_charging_saved_replay import verify_package
from charging_runtime import ChargingSessionRiskRuntime, CAT, NUM, FLAGS, SOURCES

def delta(a, b):
    try:
        if (type(a) in (int, float, np.float64, np.int64)
                and type(b) in (int, float, np.float64, np.int64)
                and math.isfinite(a) and math.isfinite(b)):
            return abs(float(a) - float(b))
    except (OverflowError, ValueError):
        pass
    return None


def diagnose(package, row_id):
    package = Path(package)
    if package.is_symlink() or not package.is_dir():
        raise ValueError("Unsafe or missing extracted Charging package")
    if type(row_id) is not int or row_id < 0:
        raise ValueError("Invalid reference row ID")
    # Exact SHA verification BEFORE loading any serialized model or CSV.
    verify_package(package)
    target = None
    with (package / "results/session_risk/healthcar_session_risk_results.jsonl").open(
            "r", encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            if item["source_id"] == f"Figshare28182251v3:row_{row_id}":
                target = item
                break
    if target is None:
        raise ValueError("Requested source row not found in verified original reference")

    post = target["asset_id"].removeprefix("CN_figshare28182251_post_")
    if post not in SOURCES["session_source"]["posts"]:
        raise ValueError("Original reference uses unapproved charging post")
    bundle = joblib.load(package / "results/session_risk/session_risk_model.joblib")
    if bundle["features"] != NUM + CAT:
        raise ValueError("Frozen feature schema mismatch")

    features = pd.read_parquet(package / "results/session_risk/session_features.parquet")
    group = features[features[CAT[0]] == post].sort_values(["start", "row_id"])
    target_rows = group[group.row_id == row_id]
    if len(target_rows) != 1 or target_rows.iloc[0]["role"] != "test":
        raise ValueError("Frozen feature row missing or not in original test split")
    target_feature = target_rows.iloc[0]

    with ZipFile(package / "data/transactions_source/Dataset.zip") as source:
        with source.open("Dataset/Charging_Data.csv") as stream:
            raw = pd.read_csv(stream, encoding="gb18030",
                              usecols=["Start Time", "End Time"] + CAT + FLAGS)
    if len(raw) != SOURCES["session_source"]["row_count"]:
        raise ValueError("Raw source row count differs from frozen binding")
    raw["row_id"] = np.arange(len(raw))
    for old, new in (("Start Time", "start"), ("End Time", "end")):
        raw[new] = pd.to_datetime(
            raw[old].str.replace("\\t", "", regex=False).str.strip(),
            errors="coerce")
    for name in CAT:
        raw[name] = raw[name].astype(str).str.replace("\\t", "", regex=False).str.strip()
    raw = raw[raw.start.notna() & raw.end.notna() & raw.end.gt(raw.start)]

    runtime = ChargingSessionRiskRuntime(post, bundle)
    for row in raw[raw[CAT[0]] == post].to_dict("records"):
        row["source_id"] = f"Figshare28182251v3:row_{row['row_id']}"
        row["reported_at"] = row["end"]
        runtime.record_completion(row)
    runtime.confirm_history_through(SOURCES["session_source"]["end"])

    starts = [
        {**{k: row[k] for k in CAT}, "start": row["start"],
         "row_id": row["row_id"],
         "source_id": f"Figshare28182251v3:row_{row['row_id']}"}
        for row in group[group.role == "test"].to_dict("records")
    ]
    if not any(item["row_id"] == row_id for item in starts):
        raise ValueError("Target source row absent from runtime test batch")

    with threadpool_limits(limits=2):
        actual_results = runtime.step_many(starts)
    matches = [(row, result) for row, result in zip(starts, actual_results)
               if row["row_id"] == row_id]
    if len(matches) != 1:
        raise ValueError("Could not locate single runtime result")
    actual = matches[0][1]
    if actual["status"] != "available":
        raise ValueError("Runtime returned unavailable status for requested test event")
    runtime_value = actual["prediction"]["value"]
    reference_value = target["estimate"]
    # Test the same model on the original saved features, then reconstructed
    # history features; no fitting, re-selection or threshold changes.
    stored = target_feature.to_dict()
    reconstructed = runtime._features_at(target_feature["start"], stored)
    fields = {}
    for key in NUM:
        x, y = stored[key], reconstructed[key]
        d = delta(x, y)
        if d is None or d != 0:
            fields[key] = {"abs_delta": d,
                           "same_type": type(x).__name__ == type(y).__name__}
    with threadpool_limits(limits=2):
        saved_probability = float(
            runtime._probabilities(pd.DataFrame([stored]))[0])
        reconstructed_probability = float(
            runtime._probabilities(pd.DataFrame([reconstructed]))[0])
    observed_probability = float(runtime_value)
    report = {
        "status": "diagnosed",
        "comparison_only": True,
        "reference_untouched": True,
        "g5_acceptance_inferred": False,
        "frozen_source_verified": True,
        "target_row_id": row_id,
        "selected_model_family": bundle["selected"],
        "calibrator_present": bundle.get("calibrator") is not None,
        "post_test_batch_size": len(starts),
        "abs_reference_vs_runtime_batch": delta(reference_value, observed_probability),
        "abs_reference_vs_stored_features": delta(reference_value, saved_probability),
        "abs_reference_vs_reconstructed_features": delta(
            reference_value, reconstructed_probability),
        "abs_stored_vs_reconstructed_features_probability": delta(
            saved_probability, reconstructed_probability),
        "abs_runtime_batch_vs_single_reconstructed_probability": delta(
            observed_probability, reconstructed_probability),
        "runtime_notification_matches_reference": (
            actual["decision"]["notification"] == target["notification"]),
        "numeric_feature_mismatch_count": len(fields),
        "numeric_feature_absolute_differences": fields,
        "safety": "Only aggregate/model deltas and feature names; no private source values or records emitted",
    }
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package-root", type=Path, required=True)
    p.add_argument("--row-id", type=int, default=18757)
    args = p.parse_args(argv)
    try:
        result = diagnose(args.package_root, args.row_id)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as e:
        print(json.dumps({
            "status": "diagnostic_failed", "error_type": type(e).__name__,
            "error": str(e), "g5_acceptance_inferred": False
        }, indent=2))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
