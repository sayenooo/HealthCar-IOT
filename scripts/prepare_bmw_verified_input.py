"""Generate a *new* versioned BMW completed-window input CSV from pinned raw data.

This prepares a trustworthy historical source replay INPUT. It is not a new EV,
external test cohort, training run or fresh physical fault validation.
"""
import argparse
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, BadZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "components/battery/scripts")]
from healthcar.bmw_raw_windows import (
    RawWindowError, audit_raw_csv_bytes, git_blob_sha1,
    hash_file, RAW_COLUMNS, SIGNAL_FIELDS, MAX_RAW_SOURCE_BYTES,
)
from run_bmw_new_input import ASSET_ID, BMW, COLUMNS, SCHEMA, UNITS, sha256_bytes


class PreparationError(ValueError):
    """The original archive, raw source or output path is incompatible."""


def require(condition, reason):
    if not condition:
        raise PreparationError(reason)


def derive_complete_windows(raw, trip, source_blob, expected_rows):
    """Derive the same completed bins as original Battery load_bmw()."""
    require(git_blob_sha1(raw) == source_blob,
            "original raw BMW Git blob differs from pinned source")
    try:
        frame = pd.read_csv(BytesIO(raw), sep=";", encoding="latin1")
        require(len(frame) == expected_rows and
                set(RAW_COLUMNS).issubset(frame.columns),
                "source schema/number of raw rows mismatched")
        df = (frame[list(RAW_COLUMNS)].rename(columns=RAW_COLUMNS)
              .apply(pd.to_numeric, errors="raise"))
        t = df["source_time_s"].to_numpy(dtype=float)
        require(len(t) > 0 and t[0] == 0 and
                len(np.unique(t)) == len(t) and
                np.isfinite(df.to_numpy(dtype=float)).all() and
                np.allclose(np.diff(t), 0.1, atol=1e-6, rtol=0),
                "source time grid or numeric measurements invalid")
        bins = np.floor((df["source_time_s"] + 1e-6) / 10).astype(int)
        count = df.groupby(bins).size()
        mean = df.groupby(bins)[list(SIGNAL_FIELDS)].mean()
        complete = mean.loc[count[count == 100].index]
        rows = []
        for bin_id, fields in complete.iterrows():
            row = {
                "asset_id": ASSET_ID, "trip_id": trip,
                "window_end_s": float(10 * (int(bin_id) + 1)),
            }
            row.update({field: float(fields[field]) for field in SIGNAL_FIELDS})
            rows.append(row)
        # Separate recheck of every input mean against the original raw bytes.
        audit = audit_raw_csv_bytes(
            raw, trip=trip, expected_git_blob_sha=source_blob,
            expected_source_rows=expected_rows, requested_rows=rows,
        )
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        if isinstance(exc, (PreparationError, RawWindowError)):
            raise
        raise PreparationError("cannot prepare source-aligned completed BMW windows") from exc
    return rows, audit


def prepare(original_zip, trip, output_dir):
    original_zip, output = Path(original_zip).resolve(), Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            "use a fresh output directory with an existing parent")
    require(trip in BMW, "unsupported physical BMW source trip")
    registry = json.loads((ROOT / "components/research_packages.json").read_text())["packages"]
    expected_zip_sha = registry["battery"]["sha256"]
    require(original_zip.is_file() and not original_zip.is_symlink() and
            hash_file(original_zip) == expected_zip_sha,
            "original Battery package is missing/modified; refuse new-input generation")
    raw_name = "HealthCar_Battery/data/raw/" + trip + ".csv"
    model_name = "HealthCar_Battery/results/models/" + trip + ".joblib"
    evidence_name = "HealthCar_Battery/EVIDENCE_SHA256.json"
    try:
        with ZipFile(original_zip) as z:
            require(all(z.namelist().count(n) == 1 for n in
                        (raw_name, model_name, evidence_name)),
                    "pinned source/model/evidence ZIP members not unique")
            require(0 < z.getinfo(raw_name).file_size <= MAX_RAW_SOURCE_BYTES,
                    "original raw source ZIP entry missing/oversized")
            raw = z.read(raw_name)
            evidence = json.loads(z.read(evidence_name))
            require(isinstance(evidence, dict) and
                    evidence.get("results/models/" + trip + ".joblib") ==
                    sha256_bytes(z.read(model_name)),
                    "frozen model identity differs from original evidence")
    except (BadZipFile, OSError, KeyError) as exc:
        raise PreparationError("original source/model ZIP unreadable") from exc

    rows, audit = derive_complete_windows(raw, trip, BMW[trip][0], BMW[trip][1])
    csv_stream = StringIO(newline="")
    writer = csv.DictWriter(csv_stream, fieldnames=list(COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            **{key: row[key] for key in ("asset_id", "trip_id")},
            **{key: format(row[key], ".17g") for key in ("window_end_s", *SIGNAL_FIELDS)},
            "source_window_sample_count": "100",
        })
    encoded = csv_stream.getvalue().encode("utf-8")
    manifest = {
        "schema_version": SCHEMA,
        "component": "battery", "task": "voltage_monitoring",
        "asset_id": ASSET_ID, "trip_id": trip,
        "time_basis": "trip_elapsed_seconds",
        "source_git_blob_sha": BMW[trip][0],
        "source_window_representation": "caller_submitted_completed_10s_means",
        "input_sha256": sha256_bytes(encoded),
        "original_package_sha256": expected_zip_sha,
        "units": UNITS,
    }
    report = {
        "status": "passed", "input_origin": "verified_original_BMW_primary_source",
        "original_zip_sha256": expected_zip_sha,
        "trip": trip, "source_10hz_rows": audit["verified_original_raw_sample_rows"],
        "complete_windows_exported": len(rows),
        "discarded_incomplete_raw_samples": BMW[trip][1] - len(rows) * 100,
        "input_csv_sha256": manifest["input_sha256"],
        "source_lineage_verified": True,
        "historical_research_trip_only": True,
        "independent_physical_ev_acceptance": False,
        "full_g5_acceptance": False,
    }
    output.mkdir(parents=False, exist_ok=False)
    try:
        with (output / "completed_windows.csv").open("xb") as fh:
            fh.write(encoded)
        (output / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (output / "input_generation_summary.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except OSError:
        (output / "input_generation_summary.json").write_text(
            json.dumps({"status": "failed", "do_not_consume": True}) + "\n")
        raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-battery-zip", type=Path, required=True)
    parser.add_argument("--trip", choices=sorted(BMW), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = prepare(args.original_battery_zip, args.trip, args.output_dir)
    except (PreparationError, RawWindowError, OSError, ValueError) as exc:
        print("G5 SOURCE PREPARATION BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
