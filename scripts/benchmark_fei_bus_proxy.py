"""Four-real-bus Fei field PROXY SOH transfer baseline, not G6 validation.

One fixed leave-one-bus-out experiment, without inferred timestamps, true SOH
or capacity-ground-truth claims. Files must match publisher API SHA-256/size.
No raw source rows or predictions are exported.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

DATASET_ID = "j9ky68gnd3"
VERSION = 3
FILES = ("vin1.csv", "vin5.csv", "vin12.csv", "vin19.csv")
FIELDS = ("SOH", "SOH(OCV)", "mileage")
RIDGE_PENALTY = 1.0
MAX_CSV_BYTES = 10 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_digest(source):
    h = hashlib.sha256()
    with source.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def verify_manifest(folder, manifest):
    require(isinstance(manifest, dict), "metadata manifest must be a JSON object")
    require(manifest.get("dataset_id") == DATASET_ID and
            manifest.get("version") == VERSION, "wrong Mendeley dataset/version")
    listed = manifest.get("files")
    require(isinstance(listed, dict) and set(listed) == set(FILES),
            "expected exactly four original published bus CSV files")
    checksums = {}
    for name in FILES:
        info = listed[name]
        require(isinstance(info, dict) and
                type(info.get("bytes")) is int and info["bytes"] > 0,
                "invalid publisher source file size")
        require(isinstance(info.get("sha256"), str) and
                len(info["sha256"]) == 64 and
                all(c in "0123456789abcdefABCDEF" for c in info["sha256"]),
                "missing publisher SHA-256")
        path = folder / name
        require(path.is_file() and
                0 < path.stat().st_size <= MAX_CSV_BYTES and
                path.stat().st_size == info["bytes"],
                "original publisher source byte size mismatch")
        digest = source_digest(path)
        require(digest == info["sha256"].lower(),
                "original CSV SHA-256 does not match publisher API")
        checksums[name] = digest
    return checksums


def load_rows(path):
    measurements = []
    invalid_rows = 0
    published_rows = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames is not None and
                set(FIELDS).issubset(set(reader.fieldnames)),
                "missing Fei original SOH/SOH(OCV)/mileage columns")
        for row in reader:
            published_rows += 1
            try:
                soh, soh_ocv, mileage = (float(row[name]) for name in FIELDS)
            except (ValueError, TypeError, KeyError):
                invalid_rows += 1
                continue
            if not (math.isfinite(soh) and
                    math.isfinite(mileage) and mileage >= 0):
                invalid_rows += 1
                continue
            # The OCV column's actual method is unknown; it is NEVER used
            # as model input or target. Even a value >1 remains uncorrected.
            measurements.append((mileage, soh, soh_ocv))
    require(len(measurements) >= 10, "too few finite proxy rows in physical bus")
    mileage = [x[0] for x in measurements]
    soh = [x[1] for x in measurements]
    ocv = [x[2] for x in measurements if math.isfinite(x[2])]
    backwards = sum(b < a for a, b in zip(mileage, mileage[1:]))
    return {
        "rows": measurements,
        "published_rows": published_rows,
        "usable_rows": len(measurements),
        "excluded_rows": invalid_rows,
        "mileage_min": min(mileage),
        "mileage_max": max(mileage),
        "source_row_order_backward_mileage_jumps": backwards,
        "proxy_soh_min": min(soh),
        "proxy_soh_max": max(soh),
        "ocv_index_above_one_count": sum(x > 1 for x in ocv),
        "ocv_index_finite_count": len(ocv),
    }


def bus_equal_mean(values):
    """Each physical bus has equal total weight, irrespective of row count."""
    return sum(sum(seq) / len(seq) for seq in values) / len(values)


def train_fixed_regressor(bus_tables):
    rows = list(bus_tables.values())
    xs = [[r[0] for r in bus["rows"]] for bus in rows]
    ys = [[r[1] for r in bus["rows"]] for bus in rows]
    xmean = bus_equal_mean(xs)
    ymean = bus_equal_mean(ys)
    x2mean = bus_equal_mean([[x*x for x in seq] for seq in xs])
    var = max(0.0, x2mean - xmean*xmean)
    scale = math.sqrt(var) if var > 1e-12 else 1.0
    zs = [[(x - xmean)/scale for x in seq] for seq in xs]
    covariance = bus_equal_mean([
        [z * (y - ymean) for z,y in zip(zrow,yrow)]
        for zrow,yrow in zip(zs,ys)
    ])
    zz = bus_equal_mean([[z*z for z in zrow] for zrow in zs])
    slope = covariance / (zz + RIDGE_PENALTY)
    return xmean, scale, ymean, slope


def compare_held_out(train, test):
    xmean, scale, baseline, slope = train_fixed_regressor(train)
    reference = test["rows"]
    constant_errors = [abs(baseline - r[1]) for r in reference]
    ridge_errors = [
        abs(baseline + slope * ((r[0] - xmean)/scale) - r[1])
        for r in reference
    ]
    min_mileage = min(r[0] for b in train.values() for r in b["rows"])
    max_mileage = max(r[0] for b in train.values() for r in b["rows"])
    within_train_range = sum(min_mileage <= r[0] <= max_mileage for r in reference)
    return {
        "held_out_rows": len(reference),
        "train_bus_count": len(train),
        "train_mileage_min": round(min_mileage, 3),
        "train_mileage_max": round(max_mileage, 3),
        "holdout_fraction_mileage_within_train_range": round(
            within_train_range / len(reference), 6),
        "constant_train_bus_mean_mae_proxy_units": round(
            sum(constant_errors) / len(reference), 6),
        "fixed_ridge_mileage_mae_proxy_units": round(
            sum(ridge_errors) / len(reference), 6),
        "ridge_penalty_frozen": RIDGE_PENALTY,
        "row_random_split": False,
        "capacity_reference_or_true_soh_claim": False,
    }


def run_study(folder, manifest):
    hashes = verify_manifest(folder, manifest)
    buses = {name: load_rows(folder / name) for name in FILES}
    result = {}
    for test_name in FILES:
        train = {k: v for k,v in buses.items() if k != test_name}
        result[test_name.removesuffix(".csv")] = compare_held_out(train, buses[test_name])
    a = sum(x["constant_train_bus_mean_mae_proxy_units"] for x in result.values()) / 4
    b = sum(x["fixed_ridge_mileage_mae_proxy_units"] for x in result.values()) / 4
    return {
        "status": "REAL_BUS_PROXY_ONLY_LEAVE_ONE_VEHICLE_OUT",
        "original_record": "https://data.mendeley.com/datasets/j9ky68gnd3/3",
        "dataset_id": DATASET_ID,
        "publisher_version": VERSION,
        "original_file_sha256_verified": hashes,
        "source_summary": {
            name.removesuffix(".csv"): {
                k: v for k,v in bus.items() if k != "rows"
            }
            for name,bus in buses.items()
        },
        "folds": result,
        "mean_4_heldout_bus_mae_equal_bus_baseline_proxy_units": round(a, 6),
        "mean_4_heldout_bus_mae_fixed_ridge_proxy_units": round(b, 6),
        "training_feature": "mileage (unit undocumented in publisher record)",
        "proxy_target": "original SOH column (unknown methodology)",
        "target_is_independently_measured_reference_soh": False,
        "target_is_true_battery_capacity": False,
        "soc_or_ocv_index_as_feature": False,
        "bus_temporal_order_verified": False,
        "original_file_count": len(FILES),
        "bus_count": len(FILES),
        "physical_vehicle_heldout_folds": 4,
        "model_is_healthcar_original_battery_model": False,
        "model_predictions_or_raw_rows_exported": False,
        "independent_passenger_ev_test": False,
        "battery_b_reference_soh_validated": False,
        "battery_g6_accepted": False,
        "limitations": [
            "Publisher gives no SOH, SOH(OCV), mileage unit or measurement definition.",
            "Mendeley files have no calendar timestamps and mileage order is inconsistent.",
            "Some SOH/OCV indexes exceed 1 and must not be relabeled as physical capacity.",
            "A leave-one-bus-out proxy benchmark on four buses is not external passenger-EV HealthCar model validation.",
            "All four bus results, including worse-than-constant transfer, are retained.",
        ],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args(argv)
    folder, manifest_path, out = (
        args.data_dir.resolve(), args.manifest.resolve(), args.output.resolve()
    )
    if (not folder.is_dir() or not manifest_path.is_file() or
            out.exists() or out == manifest_path or out.is_relative_to(folder)):
        ap.error("source folder/manifest must exist; output must be new and outside source folder")
    try:
        require(manifest_path.stat().st_size <= 65536, "publisher metadata unexpectedly large")
        meta = json.loads(manifest_path.read_text())
        report = run_study(folder, meta)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        print("Verified Mendeley published original files:", len(report["original_file_sha256_verified"]))
        print("Leave-one-bus-out proxy MAE (equal-bus mean):",
              report["mean_4_heldout_bus_mae_equal_bus_baseline_proxy_units"])
        print("Leave-one-bus-out proxy MAE (fixed ridge):",
              report["mean_4_heldout_bus_mae_fixed_ridge_proxy_units"])
        print("HealthCar G6 acceptance remains false")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
