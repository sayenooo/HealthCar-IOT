"""Read-only, bounded schema/QC gate for locally acquired Changan/IVST EV CSVs.

This program does NOT reconstruct SOH, score a fault detector, claim independent
EVs, access the network, or write any source telemetry into a Git repository.
It only produces aggregated field-presence and input-quality statistics.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

DATASET_URL = "https://ivstskl.changan.com.cn/?p=2697"
TERMS_URL = "https://ivstskl.changan.com.cn/?p=2758"
COLUMNS = (
    "terminaltime", "soc", "speed", "totalodometer", "chargestatus",
    "totalvoltage", "totalcurrent", "minvoltagebattery",
    "maxvoltagebattery", "mintemperaturevalue",
    "maxtemperaturevalue", "batteryvoltage", "probetemperatures",
)
NUMERIC = (
    "soc", "speed", "totalodometer", "totalvoltage", "totalcurrent",
    "minvoltagebattery", "maxvoltagebattery",
    "mintemperaturevalue", "maxtemperaturevalue",
)
ID_CANDIDATES = {"vin", "vehicleid", "evid", "assetid", "batteryid", "packid"}


def canonical(name):
    """Remove superficial punctuation, but never guess the physical unit."""
    return "".join(char for char in name.strip().casefold() if char.isalnum())


def inspect(path, limit):
    required = set(COLUMNS)
    counts = Counter()
    invalid_numeric = Counter()
    physical_ids = set()
    seen = 0
    prefix_only = False
    # Released EV telemetry can contain long comma-separated cell-voltage
    # arrays. Keep the standard library parser bounded but above its 128 KiB
    # default; never silently truncate a row to "repair" the source.
    csv.field_size_limit(2 * 1024 * 1024)
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        headers = reader.fieldnames
        if not headers or any(header is None for header in headers):
            raise ValueError(f"{path.name}: missing or invalid CSV header")
        normalized = [canonical(header) for header in headers]
        if any(not name for name in normalized):
            raise ValueError("invalid empty canonical column name")
        if len(normalized) != len(set(normalized)):
            raise ValueError(f"{path.name}: duplicate canonical column names")
        column_map = dict(zip(normalized, headers))
        present = sorted(required.intersection(column_map))
        missing = sorted(required.difference(column_map))
        ids = sorted(ID_CANDIDATES.intersection(column_map))
        for row in reader:
            if seen >= limit:
                prefix_only = True
                break
            seen += 1
            if None in row:
                counts["malformed_extra_columns"] += 1
            for column in present:
                raw = row.get(column_map[column])
                if raw is None or not raw.strip():
                    counts[f"missing_{column}"] += 1
                    continue
                if column in NUMERIC:
                    try:
                        value = float(raw)
                    except ValueError:
                        invalid_numeric[column] += 1
                        continue
                    if not math.isfinite(value):
                        invalid_numeric[column] += 1
                    elif (column == "soc" and not 0 <= value <= 100) or (
                        column in ("speed", "totalodometer") and value < 0
                    ):
                        invalid_numeric[column] += 1
            for column in ids:
                raw = row.get(column_map[column])
                if raw is not None and raw.strip():
                    physical_ids.add((column, raw.strip()))
    # Counts are always sampled row prefixes, not generalization claims.
    return {
        "filename_token": hashlib.sha256(path.name.encode("utf-8")).hexdigest()[:16],
        "bytes_on_disk": path.stat().st_size,
        "rows_examined": seen,
        "prefix_only": prefix_only,
        "published_columns_present": present,
        "published_columns_missing": missing,
        "additional_columns": sorted(set(column_map) - required),
        "missing_value_counts": dict(sorted(counts.items())),
        "invalid_or_out_of_range_numeric_counts": dict(sorted(invalid_numeric.items())),
        "potential_identity_columns": ids,
        "distinct_nonempty_identity_values_in_sample": len(physical_ids),
        "physical_vehicle_independence_verified": False,
        "clock_units_and_cadence_verified": False,
        "voltage_array_encoding_verified": False,
        "soh_reference_target_verified": False,
        "dated_fault_or_service_outcomes_verified": False,
        "gate": ("SCHEMA_INCOMPLETE" if missing or not seen else
                 "QUALITY_ISSUES" if counts or invalid_numeric else "SCHEMA_ONLY"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", type=Path, required=True,
                        help="Local unmodified CSV (repeat for multiple files)")
    parser.add_argument("--output", type=Path, required=True,
                        help="New JSON audit path; refuse overwrite")
    parser.add_argument("--max-rows", type=int, default=25000,
                        help="Maximum prefix rows inspected per CSV (default: 25000)")
    args = parser.parse_args(argv)
    if args.max_rows <= 0:
        parser.error("--max-rows must be positive")
    files = [p.resolve() for p in args.input]
    output = args.output.resolve()
    if len(files) != len(set(files)):
        parser.error("duplicate input paths")
    if output in files or output.exists():
        parser.error("output must be new and distinct from every input file")
    if not all(p.is_file() and p.suffix.lower() == ".csv" for p in files):
        parser.error("all inputs must be existing CSV files (extract locally first)")
    try:
        results = [inspect(path, args.max_rows) for path in files]
        report = {
            "dataset": "Changan/IVST real-world EV field-data candidate",
            "dataset_url": DATASET_URL,
            "terms_url": TERMS_URL,
            "audit_scope": "Locally supplied CSV prefix/schema/QC; no labels or model evaluation",
            "scientific_acceptance": False,
            "independent_ev_test_passed": False,
            "capacity_soh_prediction_validated": False,
            "fault_detection_validated": False,
            "data_access_permission_assessed": False,
            "notice": (
                "Vehicle identifiers, independent outcome labels, OCV-SOC calibration, "
                "reference capacity, physical battery identity, and permitted use must "
                "be established with source evidence separately. Source filenames "
                "and distinct IDs do not prove independently held-out vehicles."
            ),
            "files": results,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, ensure_ascii=False, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"Audit failed: {exc}\n")
    print(f"Audited {len(results)} local CSV(s): schema/QC only; scientific acceptance = false")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
