"""Post-discovery, protocol-fixed TUM two-ID3 temperature/time sensitivity.

The prior SoC difference was already observed; this is an exploratory
robustness analysis, not a new blinded validation. It does NOT run models,
confirm healthy controls, infer physical fault onset, or calculate EV recall.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import zipfile

from audit_bilfinger2025_defect import (
    MIN_SOURCE_BYTES, MAX_SOURCE_BYTES, published_member_checksums, require,
)
from compare_bilfinger_id3_pair import (
    SOC_BIN_EDGES, load_pair, float_columns, describe,
)

TEMP_EDGES_C = tuple(range(-20, 81, 5))
BLOCK_SECONDS = 300
MIN_JOINT_ROWS_PER_ARM = 30
MIN_BLOCKS_PER_ARM = 5


def source_measurements(df):
    import numpy as np
    arm = float_columns(df)
    require("time_s" in df.columns, "elapsed source time_s is required")
    sensor_names = sorted(
        (c for c in df.columns if re.fullmatch(r"pack_temp_\d+", c)),
        key=lambda k: int(k.rsplit("_", 1)[1]),
    )
    require(sensor_names, "no declared pack_temp_N sensor columns")
    try:
        temps = df[sensor_names].to_numpy(dtype=float)
        elapsed = df["time_s"].to_numpy(dtype=float)
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid source temperature/time measurement types") from exc
    require(np.all(np.diff(elapsed[np.isfinite(elapsed)]) >= 0),
            "source elapsed clock is not nondecreasing")
    valid = (
        arm["valid"] & np.isfinite(elapsed) & (elapsed >= 0) &
        np.isfinite(temps).all(axis=1)
    )
    # Only finite rows participate; do not manufacture replacement temperatures.
    pack_temperature = np.where(np.isfinite(temps).all(axis=1),
                                np.median(temps, axis=1), np.nan)
    arm.update({
        "sensor_names": sensor_names,
        "temp_c": pack_temperature,
        "time_s": elapsed,
        "temp_valid": valid,
        "temp_valid_rows": int(valid.sum()),
        "temp_discarded_rows": int((~valid).sum()),
    })
    require(valid.any(), "no source rows with complete measured pack temperatures")
    return arm


def soc_mask(arm, lower, upper, rows=None):
    mask = arm["temp_valid"] if rows is None else rows
    return mask & (arm["soc"] >= lower) & (
        (arm["soc"] <= upper) if upper == 100 else (arm["soc"] < upper)
    )


def temperature_mask(arm, lower, upper):
    return (arm["temp_c"] >= lower) & (
        (arm["temp_c"] <= upper) if upper == 80 else (arm["temp_c"] < upper)
    )


def first_per_clock_block(arm):
    """First admissible row in each predefined 300s elapsed-time block."""
    import numpy as np
    selected = np.flatnonzero(arm["temp_valid"])
    slots = np.floor(arm["time_s"][selected] / BLOCK_SECONDS).astype("int64")
    _, indexes = np.unique(slots, return_index=True)
    chosen = selected[indexes]
    mask = np.zeros(arm["rows"], dtype=bool)
    mask[chosen] = True
    return mask


def compare_temperature_sensitivity(fault_df, comparison_df):
    import numpy as np
    fault = source_measurements(fault_df)
    ref = source_measurements(comparison_df)
    require(fault["cell_column_names"] == ref["cell_column_names"],
            "original cell positions not identical")
    require(fault["sensor_names"] == ref["sensor_names"],
            "pack temperature sensor positions mismatch between source cars")
    arms = {"paper_fault_case": fault, "comparison_recording": ref}
    summary = {}
    for name, a in arms.items():
        good = a["temp_valid"]
        summary[name] = {
            "rows": a["rows"],
            "measured_pack_temp_sensor_columns": len(a["sensor_names"]),
            "temperature_complete_rows": a["temp_valid_rows"],
            "temperature_discarded_rows": a["temp_discarded_rows"],
            "pack_temp_median_sensor_min_c": round(float(a["temp_c"][good].min()), 3),
            "pack_temp_median_sensor_max_c": round(float(a["temp_c"][good].max()), 3),
            "elapsed_time_start_s": round(float(a["time_s"][good].min()), 3),
            "elapsed_time_end_s": round(float(a["time_s"][good].max()), 3),
            "soc_min_pct": round(float(a["soc"][good].min()), 3),
            "soc_max_pct": round(float(a["soc"][good].max()), 3),
            "voltage_spread_mv": describe(a["spread_mv"][good]),
        }

    # All fixed SoC x temperature bins, including empty/noncomparable bins.
    joint_rows = []
    for soc_start, soc_end in zip(SOC_BIN_EDGES, SOC_BIN_EDGES[1:]):
        for temp_start, temp_end in zip(TEMP_EDGES_C, TEMP_EDGES_C[1:]):
            row = {
                "soc_low_pct": soc_start, "soc_high_pct": soc_end,
                "temp_low_c": temp_start, "temp_high_c": temp_end,
            }
            for name, arm in arms.items():
                mask = soc_mask(arm, soc_start, soc_end) & temperature_mask(
                    arm, temp_start, temp_end)
                count = int(mask.sum())
                row[name] = {
                    "rows": count,
                    "spread": describe(arm["spread_mv"][mask])
                    if count >= MIN_JOINT_ROWS_PER_ARM else None,
                }
            row["comparable"] = all(
                row[name]["spread"] is not None for name in arms
            )
            row["median_difference_fault_minus_comparison_mv"] = (
                round(
                    row["paper_fault_case"]["spread"]["median_mv"] -
                    row["comparison_recording"]["spread"]["median_mv"], 3)
                if row["comparable"] else None
            )
            joint_rows.append(row)

    # Second predeclared sensitivity: fixed-clock 5-minute thinning. These
    # retained blocks remain dependent and are NOT independent EV samples.
    blocks = {name: first_per_clock_block(a) for name, a in arms.items()}
    thinned = []
    for soc_start, soc_end in zip(SOC_BIN_EDGES, SOC_BIN_EDGES[1:]):
        row = {"soc_low_pct": soc_start, "soc_high_pct": soc_end}
        for name, arm in arms.items():
            mask = soc_mask(arm, soc_start, soc_end, rows=blocks[name])
            count = int(mask.sum())
            row[name] = {
                "retained_clock_blocks": count,
                "spread": describe(arm["spread_mv"][mask])
                if count >= MIN_BLOCKS_PER_ARM else None,
            }
        row["comparable"] = all(row[name]["spread"] is not None for name in arms)
        row["median_difference_fault_minus_comparison_mv"] = (
            round(row["paper_fault_case"]["spread"]["median_mv"] -
                  row["comparison_recording"]["spread"]["median_mv"], 3)
            if row["comparable"] else None
        )
        thinned.append(row)

    return {
        "status": "EXPLORATORY_TEMPERATURE_AND_TIME_SENSITIVITY_ONLY",
        "predeclared_after_prior_soc_result": True,
        "protocol": {
            "soc_bins_pct": list(SOC_BIN_EDGES),
            "temperature_bins_c": list(TEMP_EDGES_C),
            "pack_temperature": "median of all finite pack_temp_N channels, C",
            "joint_min_rows_each_arm": MIN_JOINT_ROWS_PER_ARM,
            "elapsed_time_block_seconds": BLOCK_SECONDS,
            "first_valid_row_per_clock_block": True,
            "time_thin_min_blocks_each_arm": MIN_BLOCKS_PER_ARM,
        },
        "profiles": summary,
        "joint_soc_temperature_bins": joint_rows,
        "joint_comparable_bins": sum(r["comparable"] for r in joint_rows),
        "time_thinned_soc_bins": thinned,
        "time_thinned_comparable_bins": sum(r["comparable"] for r in thinned),
        "time_blocks_retained": {k: int(mask.sum()) for k, mask in blocks.items()},
        "fault_onset_time_confirmed": False,
        "healthy_comparison_vehicle_adjudicated": False,
        "independent_ev_cohort_validated": False,
        "model_scored": False,
        "battery_g6_accepted": False,
        "interpretation": (
            "Two physically different cars and serially correlated measurements; "
            "conditioning on BMS SoC and median pack-probe temperature does not "
            "exclude pack history, protocol, calibration, or ambient confounding. "
            "Time-block thinning is descriptive sensitivity, not an independent "
            "sample and not a validated fault predictor."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    src, dst = args.archive.resolve(), args.output.resolve()
    if not src.is_file() or src.suffix.lower() != ".zip" or src == dst or dst.exists():
        parser.error("input must be source ZIP and output a new, separate JSON")
    try:
        require(MIN_SOURCE_BYTES <= src.stat().st_size <= MAX_SOURCE_BYTES,
                "unknown official source archive size")
        with zipfile.ZipFile(src) as z:
            integrity = published_member_checksums(z)
            pair = load_pair(z)
        out = compare_temperature_sensitivity(
            pair["paper_fault_case"]["frame"],
            pair["comparison_recording"]["frame"],
        )
        out["publisher_member_integrity"] = integrity
        out["original_feather_sha256"] = {
            label: frame["raw_member_sha256"] for label, frame in pair.items()
        }
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("x", encoding="utf-8") as file:
            json.dump(out, file, indent=2, sort_keys=True, allow_nan=False)
            file.write("\n")
        print("Publisher SHA-512 members:", integrity["publisher_member_sha512_verified"])
        print("Comparable joint SoC/temperature bins:", out["joint_comparable_bins"])
        print("Comparable 300s time-thinned SoC bins:", out["time_thinned_comparable_bins"])
        print("Source-only sensitivity; scientific Battery G6 acceptance=false")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print("TEMP/TIME QC BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
