"""Vehicle-held-out cross-sectional dQ proxy benchmark on 2026 public EV summaries.

Source is publisher-compiled slow-charge dQ Ah, NOT externally measured pack
SOH/capacity. Trains a NEW simple baseline, not the original HealthCar model.
No source CSV, anonymized IDs or row-level outputs are written to GitHub.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys
from collections import defaultdict, Counter

import numpy as np

SOURCE_COMMIT = "d35101f7f9f564b343fef2a59e9b7cf85ed91429"
SOURCE_BLOB_SHA1 = "cc09b03a6c3c9ee45b0eb97785a39bc2c23c1f79"
SOURCE_REPO = "SekyungHan/battery-epidemiology"
SOURCE_URL = (
    "https://raw.githubusercontent.com/" + SOURCE_REPO + "/" + SOURCE_COMMIT
    + "/data/battery_epidemiology_anonymized.csv"
)
SOURCE_LICENSE = "CC BY 4.0 (upstream original)"
EXPECTED_VEHICLES = 1114
EXPECTED_COLUMNS = 54
MIN_GROUP = 20
FOLDS = 5
RIDGE_ALPHA = 10.0
HASH_SALT = "healthcar-ev-dq-summary-20261113-v1"
FEATURES = ("max_mileage", "avg_soc", "avg_temp", "data_months")
BLOCKED_FEATURES = {
    "bms_soh", "dq_cv", "dq_median", "n_dq_profiles",
    "kwh_per_soc_median", "kwh_per_soc_std", "cell_v_std",
    "cell_v_max_dev", "sac_range",
}
MAX_FILE_BYTES = 2 * 1024 * 1024


def require(condition, why):
    if not condition:
        raise ValueError(why)


def verify_publisher_blob(raw):
    require(0 < len(raw) <= MAX_FILE_BYTES, "unsupported original CSV byte size")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
    require(blob == SOURCE_BLOB_SHA1,
            "publisher Git blob does not match pinned original commit")
    return hashlib.sha256(raw).hexdigest()


def read_original_csv(path):
    raw = path.read_bytes()
    digest = verify_publisher_blob(raw)
    data = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(data))
    require(reader.fieldnames is not None and
            len(reader.fieldnames) == EXPECTED_COLUMNS and
            len(reader.fieldnames) == len(set(reader.fieldnames)),
            "unexpected original 54-column schema")
    required = {"vehicle_id", "analysis_subgroup", "manufacturer_group",
                "dq_median", "n_dq_profiles", "bms_soh", *FEATURES}
    require(required.issubset(set(reader.fieldnames)),
            "essential publisher source columns missing")
    rows = list(reader)
    require(len(rows) == EXPECTED_VEHICLES, "unexpected source physical EV count")
    ids = [r["vehicle_id"] for r in rows]
    require(len(ids) == len(set(ids)) and
            all(len(v) == 5 and v.startswith("V") and v[1:].isdigit()
                for v in ids),
            "de-identified vehicle IDs missing or repeated")
    return rows, digest


def finite_number(value):
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def eligibility(rows):
    groups = defaultdict(list)
    all_counts = Counter()
    missing_bms = 0
    skipped_target = Counter()
    seen = set()
    for r in rows:
        v = r["vehicle_id"]
        require(v not in seen, "same physical EV occurs more than once")
        seen.add(v)
        group = r["analysis_subgroup"]
        require(group and group.strip() == group, "missing or malformed platform")
        all_counts[group] += 1
        if finite_number(r.get("bms_soh")) is None:
            missing_bms += 1
        y = finite_number(r.get("dq_median"))
        nprofiles = finite_number(r.get("n_dq_profiles"))
        if y is None or y <= 0 or nprofiles is None or nprofiles < 1:
            skipped_target[group] += 1
            continue
        groups[group].append((v, float(y), r))
    included = {g: rs for g, rs in sorted(groups.items())
                if len(rs) >= MIN_GROUP}
    return {
        "included": included,
        "all_counts": dict(sorted(all_counts.items())),
        "target_missing_or_invalid": dict(sorted(skipped_target.items())),
        "target_present_eligible_total": sum(len(v) for v in groups.values()),
        "excluded_platforms": {
            g: {"published_vehicles": all_counts[g],
                "valid_target_vehicles": len(groups[g]),
                "reason": "fewer than 20 source vehicles with valid slow-charge dQ"}
            for g in sorted(all_counts) if g not in included
        },
        "bms_soh_unavailable_vehicles": missing_bms,
    }


def holdout_indices(items):
    """Balanced pseudonym-only hash assignment, independent of target values."""
    ordered = sorted(
        range(len(items)),
        key=lambda i: (hashlib.sha256(
            (HASH_SALT + ":" + items[i][0]).encode("utf-8")).hexdigest(),
            items[i][0]),
    )
    fold = {}
    for rank, i in enumerate(ordered):
        fold[i] = rank % FOLDS
    require(len(fold) == len(items), "source vehicle fold assignment invalid")
    return fold


def transform_feature(source_row, name):
    value = finite_number(source_row.get(name))
    if value is None:
        return float("nan")
    if name == "max_mileage":
        return math.log1p(value) if value >= 0 else float("nan")
    return value


def training_only_predict(train, test):
    """One intercept + fixed-alpha ridge, with all imputation learned in train."""
    require(FEATURES and not (set(FEATURES) & BLOCKED_FEATURES),
            "target/proxy leakage in feature contract")
    require(len(train) > len(FEATURES) and len(test) >= 1, "invalid source fold sizes")
    X_train = np.array([[transform_feature(r, k) for k in FEATURES]
                        for _, _, r in train], dtype=float)
    X_test = np.array([[transform_feature(r, k) for k in FEATURES]
                       for _, _, r in test], dtype=float)
    y_train = np.array([y for _, y, _ in train], dtype=float)
    # Training-only median, never computed from the source test vehicles.
    fill = np.array([
        float(np.median(col[np.isfinite(col)])) if np.any(np.isfinite(col)) else 0.
        for col in X_train.T
    ], dtype=float)
    X_train = np.where(np.isfinite(X_train), X_train, fill)
    X_test = np.where(np.isfinite(X_test), X_test, fill)
    means = X_train.mean(axis=0)
    scales = X_train.std(axis=0)
    scales[scales < 1e-12] = 1.
    Ztrain, Ztest = (X_train - means)/scales, (X_test - means)/scales
    base = float(y_train.mean())
    # Centered y makes intercept unpenalized; ridge penalty only on 4 slopes.
    beta = np.linalg.solve(
        Ztrain.T @ Ztrain + RIDGE_ALPHA*np.eye(len(FEATURES)),
        Ztrain.T @ (y_train - base)
    )
    constant = np.full(len(test), base)
    ridge = base + Ztest @ beta
    require(np.isfinite(ridge).all(), "nonfinite test predictions")
    return constant, ridge


def evaluate(rows):
    source = eligibility(rows)
    results = {}
    for group, items in source["included"].items():
        folds = holdout_indices(items)
        errors_a, errors_b = [], []
        fold_sizes = []
        for f in range(FOLDS):
            train = [x for i,x in enumerate(items) if folds[i] != f]
            test = [x for i,x in enumerate(items) if folds[i] == f]
            require(train and test, "platform has empty 5-fold train/test subset")
            pa, pb = training_only_predict(train, test)
            truth = np.array([x[1] for x in test])
            errors_a.extend(abs(pa - truth).tolist())
            errors_b.extend(abs(pb - truth).tolist())
            fold_sizes.append(len(test))
        require(sum(fold_sizes) == len(items) and len(errors_a) == len(items),
                "not all held-out physical EVs were scored exactly once")
        mae_a = float(np.mean(errors_a))
        mae_b = float(np.mean(errors_b))
        require(mae_a > 0, "nonpositive baseline error makes ratio undefined")
        results[group] = {
            "physical_vehicle_count": len(items),
            "fold_test_vehicle_counts": fold_sizes,
            "baseline_training_mean_mae_partial_dq_ah": round(mae_a, 6),
            "fixed_ridge_usage_mae_partial_dq_ah": round(mae_b, 6),
            "ridge_to_baseline_mae_ratio": round(mae_b / mae_a, 6),
            "ridge_lower_mae": mae_b < mae_a,
            "model_is_true_reference_capacity_predictor": False,
        }

    ratios = [x["ridge_to_baseline_mae_ratio"] for x in results.values()]
    return {
        "status": "REAL_EV_SUMMARY_HELDOUT_PARTIAL_DQ_PROXY_ONLY",
        "source": SOURCE_URL,
        "source_author_commit": SOURCE_COMMIT,
        "original_source_git_blob": SOURCE_BLOB_SHA1,
        "published_vehicle_total": len(rows),
        "released_column_count": EXPECTED_COLUMNS,
        "vehicles_with_usable_partial_dq": source["target_present_eligible_total"],
        "vehicles_without_bms_reported_soh": source["bms_soh_unavailable_vehicles"],
        "source_platform_vehicle_counts": source["all_counts"],
        "not_scored_small_source_platforms": source["excluded_platforms"],
        "source_target_missing_or_invalid_counts": source["target_missing_or_invalid"],
        "selected_platforms": len(results),
        "selected_physical_ev_total": sum(x["physical_vehicle_count"]
                                          for x in results.values()),
        "features_used": ["log1p(max_mileage)", "avg_soc", "avg_temp", "data_months"],
        "heldout_scheme": "five within-platform folds on SHA256 salted pseudonym rank, unique physical EV per fold",
        "fixed_ridge_alpha": RIDGE_ALPHA,
        "platform_results": results,
        "macro_equal_platform_ridge_to_baseline_mae_ratio": (
            round(float(np.mean(ratios)), 6) if ratios else None),
        "platforms_ridge_better": sum(x["ridge_lower_mae"] for x in results.values()),
        "platforms_constant_better_or_equal": sum(
            not x["ridge_lower_mae"] for x in results.values()),
        "target_is_partial_charge_proxy": True,
        "target_units": "Ah per paper-specific slow-charge partial voltage window",
        "reference_capacity_measured_independently": False,
        "per_vehicle_predictions_or_raw_rows_exported": False,
        "original_healthcar_model_scored": False,
        "future_time_forecast": False,
        "external_independent_healthcar_passenger_ev_validation": False,
        "battery_g6_accepted": False,
        "caveats": [
            "Cross-sectional one-row-per-vehicle, same-window usage association; not a future fault/capacity forecast.",
            "dQ per partial voltage window is not full-pack capacity or an SOH percentage.",
            "Publisher's raw charging traces and dated event labels are not publicly released.",
            "Only within-platform MAEs are comparable; different platforms have non-equivalent physical dQ scales.",
            "No independent HealthCar-source-agnostic frozen Battery model was evaluated."
        ],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    src, dst = args.source.resolve(), args.output.resolve()
    if not src.is_file() or src == dst or dst.exists():
        p.error("original publisher CSV must exist; output must be a new file")
    try:
        rows, digest = read_original_csv(src)
        report = evaluate(rows)
        report["source_original_sha256"] = digest
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        print("Original publisher Git blob verified:", SOURCE_BLOB_SHA1)
        print("Source EV:", report["published_vehicle_total"],
              "usable partial dQ:", report["vehicles_with_usable_partial_dq"])
        print("Platform benchmarks:", report["selected_platforms"],
              "heldout physical EVs:", report["selected_physical_ev_total"])
        for g, r in report["platform_results"].items():
            print(g, r["physical_vehicle_count"], "baseline MAE",
                  r["baseline_training_mean_mae_partial_dq_ah"], "ridge MAE",
                  r["fixed_ridge_usage_mae_partial_dq_ah"])
        print("No independent measured capacity/SOH or HealthCar G6 acceptance.")
        return 0
    except (OSError, ValueError, KeyError, csv.Error,
            np.linalg.LinAlgError, OverflowError) as exc:
        print("DQ PROXY BENCHMARK BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
