"""Screen *all* preregistered TUM 2025 VW/CUPRA records for source coverage.

NO fault classification, NO feature tuning on outcomes, NO healthy-control
labels, NO new independent-EV model validation. Reads original public Feather
data only after all 29 publisher SHA-512 members verify. Outputs aggregate
SoC/temperature/charging-current support COUNTS, never row measurements.
"""
import argparse
from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

from audit_bilfinger2025_defect import (
    CASE_MARK, MIN_SOURCE_BYTES, MAX_SOURCE_BYTES,
    published_member_checksums, require,
)

# Freeze every source candidate before reading new outcomes. Multiple recordings
# from FTM identify ONE physical ID.3, not five independent EVs.
CANDIDATES = (
    ("VW_ID3_JB_8A_CEE7_FTM_2021", "ID3_FTM_2021", "ID3_FTM_one_EV"),
    ("VW_ID3_JB_8A_CEE7_FTM_2023", "ID3_FTM_2023", "ID3_FTM_one_EV"),
    ("VW_ID3_JB_8A_CEE7_FTM_2024", "ID3_FTM_2024", "ID3_FTM_one_EV"),
    ("VW_ID3_FTM_JB_8A_CEE7_FTM_2024_balanced", "ID3_FTM_balanced", "ID3_FTM_one_EV"),
    ("VW_ID3_FTM_JB_8A_CEE7_FTM_2024_imbalanced", "ID3_FTM_imbalanced", "ID3_FTM_one_EV"),
    ("Cupra_Born_204_JB_8A_CEE7_CS_2024", "CUPRA_204", "CUPRA_204_one_EV"),
    ("Cupra_Born_213_JB_8A_CEE7_CS_2024", "CUPRA_213", "CUPRA_213_one_EV"),
    ("Cupra_Born_288_JB_8A_CEE7_CS_2024", "CUPRA_288", "CUPRA_288_one_EV"),
    ("Cupra_Born_349_JB_8A_CEE7_CS_2024", "CUPRA_349", "CUPRA_349_one_EV"),
    ("Cupra_Born_397_JB_8A_CEE7_CS_2024", "CUPRA_397", "CUPRA_397_one_EV"),
)
SOC_EDGES = tuple(range(0, 101, 10))
TEMP_EDGES_C = tuple(-20 + i / 2 for i in range(201))
CURRENT_EDGES_A = (0, 5, 10, 20)
TIME_BLOCK_SECONDS = 300
MIN_ROWS_PER_ARM = 30
MIN_BLOCKS_PER_ARM = 5
MAX_FEATHER_BYTES = 150 * 1024 * 1024


def declared_member(z, stem):
    members = [i for i in z.infolist()
               if not i.is_dir() and
               i.filename.rsplit("/", 1)[-1].casefold() == (stem + ".feather").casefold()]
    require(len(members) == 1, "required published recording absent or ambiguous")
    require(0 < members[0].file_size <= MAX_FEATHER_BYTES,
            "unexpected recording size")
    return members[0]


def load_available_signals(z, stem):
    """One Feather at a time. Do not compute cell-voltage defects or SOH."""
    import numpy as np
    import pyarrow.feather as feather
    info = declared_member(z, stem)
    raw = z.read(info)
    table = feather.read_table(BytesIO(raw))
    names = list(table.column_names)
    require(len(names) == len(set(names)), "duplicate source columns")
    require(all(k in names for k in ("SOC", "I", "time_s")),
            "missing measured SOC/I/time_s")
    cells = [n for n in names if re.fullmatch(r"cell_voltage_\d+", n)]
    require(len(cells) == 108 and
            set(cells) == {f"cell_voltage_{i}" for i in range(1, 109)},
            "source lacks exactly corresponding 108 cell positions")
    probes = sorted([n for n in names if re.fullmatch(r"pack_temp_\d+", n)],
                    key=lambda x: int(x.rsplit("_", 1)[1]))
    require(bool(probes), "source has no named pack-temperature probes")
    # Select ONLY measured coverage channels, never raw cell values or author Q.
    df = table.select(["SOC", "I", "time_s", *probes]).to_pandas()
    try:
        soc = df["SOC"].to_numpy(dtype=float)
        current = df["I"].to_numpy(dtype=float)
        clock = df["time_s"].to_numpy(dtype=float)
        temp_values = df[probes].to_numpy(dtype=float)
    except (ValueError, TypeError) as exc:
        raise ValueError("non-numeric coverage measurement") from exc
    finite_clock = np.isfinite(clock)
    require(np.all(np.diff(clock[finite_clock]) >= 0),
            "nonmonotonic original elapsed clock")
    finite_probes = np.isfinite(temp_values).all(axis=1)
    median_temp = np.median(temp_values, axis=1)
    valid = (np.isfinite(soc) & (soc >= 0) & (soc <= 100) &
             np.isfinite(current) & finite_clock & (clock >= 0) &
             finite_probes)
    require(valid.any(), "no valid source coverage rows")
    return {
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "rows": int(len(soc)),
        "usable_rows": int(valid.sum()),
        "temperature_probes": len(probes),
        "soc": soc, "current": current, "temperature": median_temp,
        "clock": clock, "valid": valid,
        "temp_min": float(median_temp[valid].min()),
        "temp_max": float(median_temp[valid].max()),
    }


def first_per_fixed_block(a, eligible):
    import numpy as np
    idx = np.flatnonzero(eligible)
    if len(idx) == 0:
        return np.zeros(a["rows"], dtype=bool)
    slots = np.floor(a["clock"][idx] / TIME_BLOCK_SECONDS).astype("int64")
    _, offsets = np.unique(slots, return_index=True)
    keep = np.zeros(a["rows"], dtype=bool)
    keep[idx[offsets]] = True
    return keep


def histograms(a, mask):
    import numpy as np
    points = (a["soc"][mask], a["temperature"][mask], a["current"][mask])
    pair = np.histogramdd((points[0], points[1]),
                          bins=[SOC_EDGES, TEMP_EDGES_C])[0].astype("int64")
    triple = np.histogramdd(points,
                            bins=[SOC_EDGES, TEMP_EDGES_C, CURRENT_EDGES_A])[0].astype("int64")
    return pair, triple


def candidate_coverage(case, other):
    import numpy as np
    common_low = max(case["temp_min"], other["temp_min"])
    common_high = min(case["temp_max"], other["temp_max"])
    overlapping = common_low <= common_high
    masks = {
        "case": case["valid"] & (case["temperature"] >= common_low) &
                (case["temperature"] <= common_high) if overlapping
                else np.zeros(case["rows"], dtype=bool),
        "other": other["valid"] & (other["temperature"] >= common_low) &
                 (other["temperature"] <= common_high) if overlapping
                 else np.zeros(other["rows"], dtype=bool),
    }
    full = {
        "case": histograms(case, masks["case"]),
        "other": histograms(other, masks["other"]),
    }
    subset = {
        "case": first_per_fixed_block(case, masks["case"]),
        "other": first_per_fixed_block(other, masks["other"]),
    }
    thin = {
        "case": histograms(case, subset["case"]),
        "other": histograms(other, subset["other"]),
    }
    def count(arms, grid, minimum):
        return int(((arms["case"][grid] >= minimum) &
                    (arms["other"][grid] >= minimum)).sum())

    def matching_current_cells(arms, minimum):
        # Return coarse strata for EVERY candidate in fixed source order.
        # This is coverage metadata only, never source measurements.
        accepted = np.argwhere(
            (arms["case"][1] >= minimum) & (arms["other"][1] >= minimum)
        )
        return [
            {
                "soc_band_pct": [SOC_EDGES[int(i)], SOC_EDGES[int(i)+1]],
                "temperature_band_c": [TEMP_EDGES_C[int(j)], TEMP_EDGES_C[int(j)+1]],
                "current_band_a": [CURRENT_EDGES_A[int(k)], CURRENT_EDGES_A[int(k)+1]],
                "case_count": int(arms["case"][1][i,j,k]),
                "candidate_count": int(arms["other"][1][i,j,k]),
            }
            for i,j,k in accepted
        ]
    matching_raw = matching_current_cells(full, MIN_ROWS_PER_ARM)
    matching_thin = matching_current_cells(thin, MIN_BLOCKS_PER_ARM)
    return {
        "status": (
            "NO_COMMON_TEMPERATURE_SUPPORT" if not overlapping else
            "COVERAGE_CANDIDATE_ONLY" if
            count(full, 1, MIN_ROWS_PER_ARM) > 0 else
            "NO_SHARED_SOC_TEMPERATURE_CELLS"
        ),
        "common_temperature_c": ([round(common_low, 4), round(common_high, 4)]
                                 if overlapping else None),
        "case_common_temperature_rows": int(masks["case"].sum()),
        "reference_common_temperature_rows": int(masks["other"].sum()),
        "case_five_minute_blocks_in_common_temperature": int(subset["case"].sum()),
        "reference_five_minute_blocks_in_common_temperature": int(subset["other"].sum()),
        "soc_temperature_cells_min30_each": count(full, 0, MIN_ROWS_PER_ARM),
        "soc_temperature_current_cells_min30_each": count(full, 1, MIN_ROWS_PER_ARM),
        "soc_temperature_cells_300s_min5_each": count(thin, 0, MIN_BLOCKS_PER_ARM),
        "soc_temperature_current_cells_300s_min5_each": count(thin, 1, MIN_BLOCKS_PER_ARM),
        "matched_soc_temperature_current_cells": matching_raw,
        "matched_soc_temperature_current_300s_cells": matching_thin,
    }


def screen_archive(z):
    integrity = published_member_checksums(z)
    anchor = load_available_signals(z, CASE_MARK)
    candidates = []
    for file_name, alias, group in CANDIDATES:
        item = {
            "source_alias": alias,
            "physical_vehicle_group": group,
            "source_reference_role": "measurement coverage only, HEALTH STATUS UNVERIFIED",
            "independent_of_healthcar_development": "UNVERIFIED",
        }
        try:
            reference = load_available_signals(z, file_name)
            item["source_sha256"] = reference["source_sha256"]
            item["total_rows"] = reference["rows"]
            item["usable_measurement_rows"] = reference["usable_rows"]
            item["pack_temperature_probe_columns"] = reference["temperature_probes"]
            item.update(candidate_coverage(anchor, reference))
        except (ValueError, KeyError, TypeError) as exc:
            item["status"] = "SCHEMA_OR_SOURCE_BLOCKED"
            item["blocker"] = str(exc)
        candidates.append(item)
    return {
        "status": "G6_FIELD_COVERAGE_SCREENED_NO_SCIENTIFIC_ACCEPTANCE",
        "source": "Bilfinger et al. 2025 mediaTUM 1765567; public 29-member SHA-512 verified ZIP",
        "source_integrity": integrity,
        "source_anchor": {
            "role": "paper-labelled defective-cell VW ID3; onset time unknown",
            "source_sha256": anchor["source_sha256"],
            "rows": anchor["rows"],
            "usable_rows": anchor["usable_rows"],
            "temperature_probe_columns": anchor["temperature_probes"],
        },
        "fixed_protocol": {
            "soc_bins_percent": list(SOC_EDGES),
            "temperature_bins_c": [TEMP_EDGES_C[0], TEMP_EDGES_C[-1]],
            "temperature_step_c": 0.5,
            "current_bands_a": [list(CURRENT_EDGES_A[i:i+2])
                                for i in range(len(CURRENT_EDGES_A)-1)],
            "min_original_rows_each": MIN_ROWS_PER_ARM,
            "time_block_seconds": TIME_BLOCK_SECONDS,
            "min_time_blocks_each": MIN_BLOCKS_PER_ARM,
            "raw_source_selection": "all five FTM VW recordings and five CUPRA recordings; no winner selection",
        },
        "candidates": candidates,
        "candidate_recordings_examined": len(CANDIDATES),
        "source_physical_groups": ["ID3_GB_fault_case", "ID3_FTM_one_EV",
                                   "CUPRA_204_one_EV", "CUPRA_213_one_EV",
                                   "CUPRA_288_one_EV", "CUPRA_349_one_EV",
                                   "CUPRA_397_one_EV"],
        "candidate_recording_pass_temperature_soc": sum(
            i.get("soc_temperature_cells_min30_each", 0) > 0 for i in candidates),
        "candidate_recording_pass_temperature_soc_current": sum(
            i.get("soc_temperature_current_cells_min30_each", 0) > 0 for i in candidates),
        "candidate_recording_pass_all_conditions_including_300s": sum(
            i.get("soc_temperature_current_cells_300s_min5_each", 0) > 0 for i in candidates),
        "healthy_negative_controls_verified": False,
        "independent_of_existing_healthcar_sources_verified": False,
        "model_scored": False,
        "battery_a_fault_recall_fpr_estimated": False,
        "battery_b_reference_soh_evaluated": False,
        "battery_g6_accepted": False,
        "interpretation": (
            "Observational coverage feasibility only; repeated FTM records represent ONE EV, "
            "CUPRA identities versus previous HealthCar Thermal remain unknown, no normal "
            "reference has independent fault-free adjudication, no dated positive event, "
            "and shared bins alone do not establish causal or EV model validity."
        ),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args(argv)
    source, destination = args.archive.resolve(), args.output.resolve()
    if not source.is_file() or source.suffix.lower() != ".zip" or \
            source == destination or destination.exists():
        ap.error("original source ZIP must exist; output must be a new separate JSON")
    try:
        require(MIN_SOURCE_BYTES <= source.stat().st_size <= MAX_SOURCE_BYTES,
                "unexpected original TUM ZIP size")
        with zipfile.ZipFile(source) as archive:
            result = screen_archive(archive)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as f:
            json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        print("Source hashes verified:", result["source_integrity"]["publisher_member_sha512_verified"])
        print("Candidates screened:", len(result["candidates"]))
        print("Matching SoC/temp/current records:",
              result["candidate_recording_pass_temperature_soc_current"])
        print("Matching after 300s thinning:",
              result["candidate_recording_pass_all_conditions_including_300s"])
        print("Scientific G6 acceptance: FALSE")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print("G6 COVERAGE BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
