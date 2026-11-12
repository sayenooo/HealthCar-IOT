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

# This Nextcloud public share dynamically re-packs its outer ZIP: independent
# downloads of the same size had DIFFERENT container SHA-256 on 13 Nov 2026.
# Pin the files to the publisher's internal checksums.sha512 instead.
MIN_SOURCE_BYTES = 250_000_000
MAX_SOURCE_BYTES = 360_000_000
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



def published_member_checksums(archive):
    """Verify all original member bytes against bundled checksums.sha512."""
    checksum_entries = [
        i for i in archive.infolist()
        if i.filename.rstrip("/").split("/")[-1] == "checksums.sha512"
    ]
    require(len(checksum_entries) == 1, "expected exactly one publisher checksums.sha512")
    src = checksum_entries[0]
    require(0 < src.file_size < 300000, "invalid checksums.sha512 size")
    content = archive.read(src).decode("utf-8-sig")
    listed = {}
    for line in content.splitlines():
        if not line.strip():
            continue
        # GNU coreutils sha512sum: DIGEST [ *]PATH
        match = re.fullmatch(r"([0-9a-fA-F]{128})\s+\*?(.+)", line.strip())
        if match:
            digest, name = match.group(1).lower(), match.group(2)
        else:
            # BSD format: SHA512 (PATH) = DIGEST
            match = re.fullmatch(r"SHA512\s+\((.+)\)\s*=\s*([0-9a-fA-F]{128})", line.strip())
            require(match is not None, "unrecognized publisher sha512 line")
            name, digest = match.group(1), match.group(2).lower()
        name = name.replace("\\", "/")
        while name.startswith("./"):
            name = name[2:]
        require(name and ".." not in name.split("/"), "untrusted checksum member path")
        require(name not in listed, "duplicated publisher checksum path")
        listed[name] = digest
    require(len(listed) == 29, "unexpected number of publisher member checksums")
    all_zip_members = [i for i in archive.infolist() if not i.is_dir() and i != src]
    require(len(all_zip_members) == 29, "unexpected number of real source member files")
    matched = set()
    defect_sha512 = None
    for relative, expected in listed.items():
        candidates = [
            i for i in all_zip_members
            if i.filename == relative or i.filename.endswith("/" + relative)
        ]
        require(len(candidates) == 1, "missing or ambiguous published member path")
        item = candidates[0]
        require(item.filename not in matched, "one ZIP member reused for multiple checksums")
        matched.add(item.filename)
        h = hashlib.sha512()
        with archive.open(item) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(block)
        require(h.hexdigest() == expected, "publisher SHA512 mismatch for member")
        if CASE_MARK.casefold() in item.filename.casefold():
            defect_sha512 = expected
    require(len(matched) == 29 and defect_sha512 is not None,
            "publisher manifest does not cover the faulty-ID3 source")
    return {"publisher_member_sha512_verified": len(matched),
            "defective_id3_publisher_sha512": defect_sha512}


def audit(path):
    observed_size = path.stat().st_size
    require(MIN_SOURCE_BYTES <= observed_size <= MAX_SOURCE_BYTES,
            "unexpected official release size")
    with path.open("rb") as f:
        observed_zip_sha256 = sha256(f)
    with zipfile.ZipFile(path) as archive:
        publisher = published_member_checksums(archive)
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
        "observed_outer_zip_sha256_not_stable": observed_zip_sha256,
        "observed_outer_zip_bytes": observed_size,
        "outer_zip_sha_is_not_the_content_pin": True,
        **publisher,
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
