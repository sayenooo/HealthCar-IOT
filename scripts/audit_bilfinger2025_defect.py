"""Read-only metadata/feature-availability QC of original TUM 2025 faulty-ID.3 file.

This does NOT score a HealthCar model, infer fault onset, or invent SOH labels.
Install pyarrow and pandas only to inspect the feather table, and keep the
305 MB public source ZIP outside the repository.
"""
import argparse
from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

SOURCE_SHA256 = "e34bc65602e0aa2afff2c7ab754f985eb6a6f6a0b91927b6d51cb20e622b36ce"
SOURCE_BYTES = 305568300
SOURCE_URL = "https://mediatum.ub.tum.de/1765567"
CASE_MARK = "VW_ID3_JB_8A_CEE7_GB_2024_cell_defect"
MAX_FEATHER_BYTES = 50 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(chunk)
    return h.hexdigest()


def choose_case(members):
    candidates = [m for m in members if
                  CASE_MARK.casefold() in m.filename.casefold()
                  and m.filename.casefold().endswith(".feather")]
    require(len(candidates) == 1, "expected exactly one public faulty-ID3 Feather")
    selected = candidates[0]
    require(0 < selected.file_size <= MAX_FEATHER_BYTES,
            "faulty-ID3 Feather exceeds bounded size")
    return selected


def summarize_table(table):
    import numpy as np
    names = list(table.column_names)
    require(len(names) == len(set(names)), "duplicate Feather columns")
    require(table.num_rows > 0, "empty published case")
    required = {"U", "I", "SOC"}
    require(required.issubset(set(names)), "missing published pack measurement columns")
    cell_cols = sorted(c for c in names if re.fullmatch(r"cell_voltage_\d+", c))
    require(cell_cols, "faulty-cell measurement file has no cell-voltage columns")
    df = table.to_pandas()
    # The following are descriptive source features, never a fault classifier.
    summary = {}
    for key in ("U", "I", "SOC", "time_s", "Q"):
        if key not in df:
            continue
        try:
            s = np.asarray(df[key], dtype=float)
        except (TypeError, ValueError) as exc:
            raise ValueError("non-numeric documented column: " + key) from exc
        finite = s[np.isfinite(s)]
        summary[key] = {
            "observed_rows": int(finite.size),
            "nonfinite_rows": int(s.size - finite.size),
            "min": float(finite.min()) if finite.size else None,
            "max": float(finite.max()) if finite.size else None,
        }
    frame = df[cell_cols].apply(__import__("pandas").to_numeric, errors="coerce")
    values = frame.to_numpy(dtype=float)
    all_nan = np.isnan(values).all(axis=1)
    widths = np.full(values.shape[0], np.nan)
    if (~all_nan).any():
        usable = values[~all_nan]
        # Ignore nonfinite entries without fabricating replacement voltages.
        usable = np.where(np.isfinite(usable), usable, np.nan)
        widths[~all_nan] = np.nanmax(usable, axis=1) - np.nanmin(usable, axis=1)
    widths = widths[np.isfinite(widths)]
    return {
        "rows": int(table.num_rows),
        "columns": len(names),
        "cell_voltage_columns": len(cell_cols),
        "cell_voltage_finite_values": int(np.isfinite(values).sum()),
        "cell_voltage_missing_or_nonfinite_values": int(values.size - np.isfinite(values).sum()),
        "cell_voltage_rows_with_no_finite_values": int(all_nan.sum()),
        "cell_voltage_range_spread_v": {
            "n_rows": int(widths.size),
            "median": float(np.median(widths)) if widths.size else None,
            "p95": float(np.percentile(widths, 95)) if widths.size else None,
            "maximum": float(np.max(widths)) if widths.size else None,
        },
        "documented_pack_columns": summary,
        "calendar_fault_onset_time_known": False,
        "label": "paper-reported defective cell, not a timestamped onset",
        "standard_full_voltage_window_soh_validated": False,
        "prospective_battery_a_metrics_validated": False,
        "independent_physical_ev_overlap_excluded": False,
        "model_scored": False,
        "battery_g6_accepted": False,
    }


def audit(path):
    require(path.stat().st_size == SOURCE_BYTES, "unexpected ZIP byte count")
    with path.open("rb") as f:
        require(sha256(f) == SOURCE_SHA256, "original public ZIP SHA-256 mismatch")
    with zipfile.ZipFile(path) as archive:
        case = choose_case(archive.infolist())
        data = archive.read(case)
        require(len(data) == case.file_size, "Feather length mismatch")
    try:
        import pyarrow.feather as feather
    except ImportError as exc:
        raise ValueError("pyarrow is required only to inspect the Feather source") from exc
    stats = summarize_table(feather.read_table(BytesIO(data)))
    return {
        "status": "ORIGINAL_TUM_FAULT_CASE_SCHEMA_QC_ONLY",
        "data_source": SOURCE_URL,
        "source_archive_sha256": SOURCE_SHA256,
        "public_case_name": CASE_MARK,
        "source_case_feather_sha256": hashlib.sha256(data).hexdigest(),
        "source_case_feather_bytes": len(data),
        "source_files_committed": False,
        "case_quality": stats,
        "independent_ev_model_evaluation_passed": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    archive, output = args.archive.resolve(), args.output.resolve()
    if not archive.is_file() or archive.suffix.lower() != ".zip" or \
            output == archive or output.exists():
        parser.error("input must be a local original ZIP; output must be new")
    try:
        report = audit(archive)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("QC BLOCKED: " + str(exc), file=sys.stderr)
        return 1
    print("PASS: original public Feather schema and aggregate QC; no G6 EV acceptance")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
