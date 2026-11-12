"""Post-discovery strict common-temperature-support study for two VW ID.3 EVs.

Uses the exact original publisher-verified Feather source members. This is
descriptive and exploratory ONLY; no HealthCar model, labels for prospective
onset, or independently adjudicated healthy negative vehicle are available.
"""
import argparse
import json
from pathlib import Path
import sys
import zipfile

from audit_bilfinger2025_defect import (
    MIN_SOURCE_BYTES, MAX_SOURCE_BYTES, published_member_checksums, require,
)
from compare_bilfinger_id3_pair import SOC_BIN_EDGES, load_pair, describe
from compare_bilfinger_id3_temperature_time import source_measurements

TEMP_HALF_DEGREES_C = tuple(i / 2 for i in range(40, 61))
TIME_BLOCK_SECONDS = 300
MIN_ROWS = 30
MIN_BLOCKS = 5


def _soc_mask(a, lower, upper):
    return (a["soc"] >= lower) & (
        (a["soc"] <= upper) if upper == 100 else (a["soc"] < upper)
    )


def _temp_bin(a, lower, upper):
    return (a["temp_c"] >= lower) & (
        (a["temp_c"] <= upper) if upper == 30 else (a["temp_c"] < upper)
    )


def _first_in_eligible_blocks(a, eligible):
    """First valid within exact common-temperature support in each 300s block."""
    import numpy as np
    idx = np.flatnonzero(eligible)
    if not idx.size:
        return np.zeros(a["rows"], dtype=bool)
    slots = np.floor(a["time_s"][idx] / TIME_BLOCK_SECONDS).astype("int64")
    # np.unique returns indices of first occurrence and never uses signal strength.
    _, first_positions = np.unique(slots, return_index=True)
    selected = idx[first_positions]
    out = np.zeros(a["rows"], dtype=bool)
    out[selected] = True
    return out


def compare_narrow_support(fault_df, reference_df):
    import numpy as np
    fault = source_measurements(fault_df)
    reference = source_measurements(reference_df)
    require(fault["cell_column_names"] == reference["cell_column_names"],
            "two vehicles do not share the declared 108 voltage positions")
    require(fault["sensor_names"] == reference["sensor_names"],
            "two vehicles do not share the declared pack-temperature positions")
    a = {"paper_fault_case": fault, "comparison_recording": reference}
    lows = [float(x["temp_c"][x["temp_valid"]].min()) for x in a.values()]
    highs = [float(x["temp_c"][x["temp_valid"]].max()) for x in a.values()]
    common_min, common_max = max(lows), min(highs)
    has_overlap = common_min <= common_max
    # Only fixed source-quality-valid rows inside BOTH empirical temperature
    # ranges. A common range alone does not imply matching temperatures per SoC.
    common = {
        name: (arm["temp_valid"] &
               (arm["temp_c"] >= common_min) &
               (arm["temp_c"] <= common_max)) if has_overlap
        else np.zeros(arm["rows"], dtype=bool)
        for name, arm in a.items()
    }
    thin = {name: _first_in_eligible_blocks(arm, common[name])
            for name, arm in a.items()}
    coverage = {}
    for name, arm in a.items():
        valid = arm["temp_valid"]
        shared = common[name]
        coverage[name] = {
            "all_source_rows": arm["rows"],
            "valid_measured_rows": int(valid.sum()),
            "source_temp_min_c": float(arm["temp_c"][valid].min()),
            "source_temp_max_c": float(arm["temp_c"][valid].max()),
            "exact_common_support_rows": int(shared.sum()),
            "excluded_outside_common_support_or_invalid": int((~shared).sum()),
            "exact_common_support_median_temp_c":
                round(float(np.median(arm["temp_c"][shared])), 4)
                if shared.any() else None,
            "five_minute_blocks_with_eligible_rows": int(thin[name].sum()),
        }

    # Full predeclared 10x20 grid, never selecting the winning bin.
    results = []
    thinned_results = []
    for s0, s1 in zip(SOC_BIN_EDGES, SOC_BIN_EDGES[1:]):
        for t0, t1 in zip(TEMP_HALF_DEGREES_C, TEMP_HALF_DEGREES_C[1:]):
            key = {"soc_low_pct": s0, "soc_high_pct": s1,
                   "temp_low_c": t0, "temp_high_c": t1}
            row = dict(key)
            timed = dict(key)
            for name, arm in a.items():
                eligible = common[name] & _soc_mask(arm, s0, s1) & _temp_bin(arm, t0, t1)
                thin_eligible = thin[name] & _soc_mask(arm, s0, s1) & _temp_bin(arm, t0, t1)
                count = int(eligible.sum())
                n_blocks = int(thin_eligible.sum())
                row[name] = {
                    "rows": count,
                    "temperature_median_c": round(float(np.median(arm["temp_c"][eligible])), 4)
                    if count else None,
                    "spread": describe(arm["spread_mv"][eligible]) if count >= MIN_ROWS else None,
                }
                timed[name] = {
                    "blocks": n_blocks,
                    "temperature_median_c": round(float(np.median(arm["temp_c"][thin_eligible])), 4)
                    if n_blocks else None,
                    "spread": describe(arm["spread_mv"][thin_eligible]) if n_blocks >= MIN_BLOCKS else None,
                }
            for item in (row, timed):
                paired = all(item[name]["spread"] is not None for name in a)
                item["comparable"] = paired
                item["fault_minus_comparison_median_spread_mv"] = (
                    round(item["paper_fault_case"]["spread"]["median_mv"] -
                          item["comparison_recording"]["spread"]["median_mv"], 3)
                    if paired else None
                )
            results.append(row)
            thinned_results.append(timed)
    n = sum(x["comparable"] for x in results)
    nt = sum(x["comparable"] for x in thinned_results)
    status = (
        "NO_COMMON_TEMPERATURE_SUPPORT" if not has_overlap else
        "NOT_COMPARABLE_UNDER_NARROW_TEMPERATURE" if n == 0 else
        "EXPLORATORY_NARROW_TEMPERATURE_COMPARISON_ONLY"
    )
    return {
        "status": status,
        "study_type": "post-discovery observational robustness; not a blind independent model test",
        "protocol": {
            "fixed_soc_bin_edges_pct": list(SOC_BIN_EDGES),
            "fixed_temperature_bin_edges_c": list(TEMP_HALF_DEGREES_C),
            "minimum_original_rows_per_vehicle_per_joint_bin": MIN_ROWS,
            "fixed_time_block_seconds": TIME_BLOCK_SECONDS,
            "minimum_thinned_blocks_per_vehicle_per_joint_bin": MIN_BLOCKS,
            "eligible_block_choice": "first valid row in exact shared-temperature support per source clock block",
            "physical_units": "median of 19 pack_temp probes in C; max-minus-min of 108 cell series voltages in mV",
        },
        "empirical_common_temperature_support_c": (
            [round(common_min, 5), round(common_max, 5)] if has_overlap else None
        ),
        "profiles": coverage,
        "all_fixed_soc_temperature_cells": results,
        "all_fixed_soc_temperature_thinned_cells": thinned_results,
        "total_predeclared_cells": len(results),
        "raw_comparable_cells": n,
        "thinned_comparable_cells": nt,
        "healthy_vehicle_adjudicated": False,
        "fault_onset_independently_dated": False,
        "model_scored": False,
        "independent_ev_fault_prediction_validated": False,
        "battery_g6_accepted": False,
        "caveat": (
            "Even a shared 0.5C temperature band and 300-second thinning do not "
            "remove systematic pack age/history, source calibration and temperature "
            "distribution differences between TWO vehicles. Rows and time blocks "
            "are not independent vehicles; no recall, FPR, SOH MAE or causal "
            "fault prediction inference is supported."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    src, dst = args.archive.resolve(), args.output.resolve()
    if not src.is_file() or src.suffix.lower() != ".zip" or src == dst or dst.exists():
        parser.error("source ZIP must exist; output must be new and separate")
    try:
        require(MIN_SOURCE_BYTES <= src.stat().st_size <= MAX_SOURCE_BYTES,
                "unrecognized published source archive size")
        with zipfile.ZipFile(src) as z:
            integrity = published_member_checksums(z)
            tables = load_pair(z)
        result = compare_narrow_support(
            tables["paper_fault_case"]["frame"],
            tables["comparison_recording"]["frame"],
        )
        result["source_integrity"] = integrity
        result["source_member_sha256"] = {
            k: table["raw_member_sha256"] for k, table in tables.items()
        }
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2, sort_keys=True, allow_nan=False)
            output.write("\n")
        print("Publisher inner SHA512 verified:", integrity["publisher_member_sha512_verified"])
        print("Common temperature support:", result["empirical_common_temperature_support_c"])
        print("Comparable fixed 0.5C x SOC bins:", result["raw_comparable_cells"])
        print("Comparable thinned bins:", result["thinned_comparable_cells"])
        print("Status:", result["status"], "model scored=false, G6 accepted=false")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print("NARROW TEMP QC BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
