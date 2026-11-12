"""Predeclared descriptive paired ID.3 source analysis; NEVER model validation.

One paper-identified faulty VW ID.3 and one different published reference
VW ID.3 charging recording. This is not a blinded cohort or proven
independently confirmed healthy control. Do not fit, optimize thresholds,
calculate an EV-level recall/FPR, or make a fault-onset claim.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import zipfile

from audit_bilfinger2025_defect import (
    CASE_MARK, MAX_FEATHER_BYTES, MIN_SOURCE_BYTES, MAX_SOURCE_BYTES,
    published_member_checksums, require,
)

REFERENCE_MARK = "VW_ID3_JB_8A_CEE7_FTM_2024"
SOC_BIN_EDGES = tuple(range(0, 101, 10))
# Fixed, externally specified current bands in amperes. Never select bounds
# based on either specimen's observed data or labels.
CURRENT_BANDS_A = ((0.0, 5.0), (5.0, 10.0), (10.0, 20.0))
MIN_ROWS_PER_ARM = 30


def choose_exact_member(archive, stem):
    # Fully declared source file stem. No discovery/ranking by model outcome.
    candidates = [
        info for info in archive.infolist()
        if info.filename.rsplit("/", 1)[-1].casefold() == (stem + ".feather").casefold()
    ]
    require(len(candidates) == 1, f"expected exactly one declared file: {stem}")
    info = candidates[0]
    require(0 < info.file_size < MAX_FEATHER_BYTES,
            f"source Feather outside size limit: {stem}")
    return info


def load_pair(archive):
    try:
        import pyarrow.feather as feather
    except ImportError as exc:
        raise ValueError("pyarrow is needed to read the two published Feather files") from exc
    outputs = {}
    for role, name in (("paper_fault_case", CASE_MARK),
                       ("comparison_recording", REFERENCE_MARK)):
        info = choose_exact_member(archive, name)
        data = archive.read(info)
        require(len(data) == info.file_size, f"truncated member {name}")
        import hashlib
        outputs[role] = {
            "frame": feather.read_table(BytesIO(data)).to_pandas(),
            "raw_member_sha256": hashlib.sha256(data).hexdigest(),
            "raw_member_bytes": len(data),
        }
    return outputs


def float_columns(df):
    """Predeclare only *measured* channels, never author-derived Q/E."""
    import numpy as np
    require(len(set(df.columns)) == len(df.columns), "duplicate source columns")
    require(all(name in df.columns for name in ("SOC", "I", "U")),
            "missing pack SoC/current/voltage")
    # Numeric order, and identical cell positions across both arms required.
    names = sorted(
        (name for name in df.columns
         if re.fullmatch(r"cell_voltage_\d+", name)),
        key=lambda name: int(name.rsplit("_", 1)[1]),
    )
    require(len(names) == 108, "expected exactly 108 physical series-position channels")
    try:
        soc = df["SOC"].to_numpy(dtype=float)
        current = df["I"].to_numpy(dtype=float)
        voltage = df["U"].to_numpy(dtype=float)
        cells = df[names].to_numpy(dtype=float)
    except (ValueError, TypeError) as exc:
        raise ValueError("non-numeric signal in declared measured source channels") from exc
    valid = (np.isfinite(soc) & (soc >= 0) & (soc <= 100) &
             np.isfinite(current) & np.isfinite(voltage) &
             np.isfinite(cells).all(axis=1))
    # Do not replace/mask anomalous cell voltages as they may be the signal.
    spreads = (cells.max(axis=1) - cells.min(axis=1)) * 1000.0
    low_gap = (np.median(cells, axis=1) - cells.min(axis=1)) * 1000.0
    high_gap = (cells.max(axis=1) - np.median(cells, axis=1)) * 1000.0
    return {
        "rows": int(len(df)), "columns": len(df.columns),
        "cells": len(names), "cell_column_names": names,
        "valid_rows": int(valid.sum()),
        "discarded_rows": int((~valid).sum()),
        "soc": soc, "current": current, "voltage": voltage,
        "valid": valid,
        "spread_mv": spreads,
        "low_gap_mv": low_gap,
        "high_gap_mv": high_gap,
    }


def describe(vals):
    import numpy as np
    require(len(vals) > 0, "empty slice not evaluable")
    return {
        "median_mv": round(float(np.median(vals)), 3),
        "p95_mv": round(float(np.percentile(vals, 95)), 3),
        "maximum_mv": round(float(np.max(vals)), 3),
    }


def compare_tables(case_df, reference_df):
    """Deterministic protocol; outcome comparisons remain purely descriptive."""
    import numpy as np
    case = float_columns(case_df)
    ref = float_columns(reference_df)
    require(case["cell_column_names"] == ref["cell_column_names"],
            "unmatched cell positions; no comparison")
    profiles = {"paper_fault_case": case, "comparison_recording": ref}
    summaries = {}
    for role, arm in profiles.items():
        ok = arm["valid"]
        require(ok.any(), "one arm has no usable measured rows")
        summaries[role] = {
            "rows": arm["rows"], "usable_rows": arm["valid_rows"],
            "discarded_rows": arm["discarded_rows"], "cell_positions": arm["cells"],
            "soc_valid_min_pct": round(float(arm["soc"][ok].min()), 3),
            "soc_valid_max_pct": round(float(arm["soc"][ok].max()), 3),
            "current_valid_min_a": round(float(arm["current"][ok].min()), 3),
            "current_valid_max_a": round(float(arm["current"][ok].max()), 3),
            "global_spread": describe(arm["spread_mv"][ok]),
            "global_lower_cell_gap": describe(arm["low_gap_mv"][ok]),
            "global_upper_cell_gap": describe(arm["high_gap_mv"][ok]),
        }

    # Fixed half-open 10-percentage-point BMS SoC bins; last includes SoC 100.
    bins = []
    for a, b in zip(SOC_BIN_EDGES, SOC_BIN_EDGES[1:]):
        row = {"soc_low_pct": a, "soc_high_pct": b,
               "current_band_a": None}
        for role, arm in profiles.items():
            mask = arm["valid"] & (arm["soc"] >= a) & (
                (arm["soc"] <= b) if b == 100 else (arm["soc"] < b))
            row[role] = {"rows": int(mask.sum()),
                         "spread": describe(arm["spread_mv"][mask]) if
                         mask.sum() >= MIN_ROWS_PER_ARM else None}
        if (row["paper_fault_case"]["spread"] is not None and
                row["comparison_recording"]["spread"] is not None):
            row["median_difference_fault_minus_comparison_mv"] = round(
                row["paper_fault_case"]["spread"]["median_mv"] -
                row["comparison_recording"]["spread"]["median_mv"], 3)
            row["comparable"] = True
        else:
            row["median_difference_fault_minus_comparison_mv"] = None
            row["comparable"] = False
        bins.append(row)

    # Predeclared secondary conditioning, never data-optimized thresholds.
    # If currents do not overlap, mark NOT COMPARABLE rather than selecting
    # post-hoc ranges that make the signal separation look favorable.
    conditioned = []
    for a, b in zip(SOC_BIN_EDGES, SOC_BIN_EDGES[1:]):
        for c0, c1 in CURRENT_BANDS_A:
            row = {"soc_low_pct": a, "soc_high_pct": b,
                   "current_low_a": c0, "current_high_a": c1}
            for role, arm in profiles.items():
                mask = (arm["valid"] & (arm["soc"] >= a) &
                        ((arm["soc"] <= b) if b == 100 else (arm["soc"] < b)) &
                        (arm["current"] >= c0) & (arm["current"] < c1))
                row[role] = {
                    "rows": int(mask.sum()),
                    "spread": describe(arm["spread_mv"][mask])
                    if mask.sum() >= MIN_ROWS_PER_ARM else None,
                }
            row["comparable"] = all(row[role]["spread"] is not None for role in profiles)
            row["median_difference_fault_minus_comparison_mv"] = (
                round(row["paper_fault_case"]["spread"]["median_mv"] -
                      row["comparison_recording"]["spread"]["median_mv"], 3)
                if row["comparable"] else None
            )
            conditioned.append(row)
    return {
        "status": "TWO_ID3_DESCRIPTIVE_MEASUREMENT_COMPARISON_ONLY",
        "protocol": {
            "soc_bins_pct": list(SOC_BIN_EDGES),
            "current_bands_a": [list(pair) for pair in CURRENT_BANDS_A],
            "minimum_rows_per_arm_per_bin": MIN_ROWS_PER_ARM,
            "signal": "max-minus-min voltage across 108 positions (mV)",
            "binning": "fixed BMS SoC 10%-point bins; fixed current bands; row summaries",
            "comparison_role": "non-defect-labelled published reference charging record, not medically/physically adjudicated healthy",
            "predeclared_before_inspection": True,
        },
        "profiles": summaries,
        "soc_only_bins": bins,
        "soc_and_current_bins": conditioned,
        "soc_only_comparable_bins": sum(r["comparable"] for r in bins),
        "soc_and_current_comparable_bins": sum(r["comparable"] for r in conditioned),
        "fault_onset_time_known": False,
        "prospective_predictive_warning_validated": False,
        "independent_vehicle_cohort_scored": False,
        "model_scored": False,
        "battery_g6_accepted": False,
        "interpretation": (
            "Descriptive rows within two physical vehicles are serially correlated. "
            "Differences cannot be attributed uniquely to faulty-cell status; charging "
            "conditions, pack history, temperature, age and source protocol may differ. "
            "No inferential p-value, false-positive rate, recall or SOH ground truth "
            "has been estimated."
        ),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    archive, target = args.archive.resolve(), args.output.resolve()
    if not archive.is_file() or archive.suffix.lower() != ".zip" or \
            archive == target or target.exists():
        p.error("source ZIP must exist and output path must be a new file")
    try:
        n = archive.stat().st_size
        require(MIN_SOURCE_BYTES <= n <= MAX_SOURCE_BYTES, "unrecognized public archive size")
        with zipfile.ZipFile(archive) as z:
            integrity = published_member_checksums(z)  # all 29 source members!
            tables = load_pair(z)
        report = compare_tables(
            tables["paper_fault_case"]["frame"],
            tables["comparison_recording"]["frame"],
        )
        report["source_integrity"] = integrity
        report["source_member_sha256"] = {
            role: value["raw_member_sha256"] for role, value in tables.items()
        }
        report["source_member_bytes"] = {
            role: value["raw_member_bytes"] for role, value in tables.items()
        }
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2, sort_keys=True, allow_nan=False)
            out.write("\n")
        print(f"PASS: {integrity['publisher_member_sha512_verified']}/29 internal SHA-512 verified")
        print("BMS SoC bins comparable:", report["soc_only_comparable_bins"],
              "SoC+current bins comparable:", report["soc_and_current_comparable_bins"])
        print("Two-car descriptive research only; Battery G6 accepted: false")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
