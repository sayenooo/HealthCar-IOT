"""Read-only inventory of RWTH Aachen's published nine-EV 2024 source ZIP.

This is *not* a capacity-label audit or independent HealthCar model test.
No raw rows or human identifiers are collected or committed.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from collections import Counter
import sys
import zipfile

SOURCE_URL = (
    "https://publications.rwth-aachen.de/record/979878/files/"
    "Electric_Vehicle_and_Battery_Data.zip"
)
PUBLISHER_DOI = "10.18154/RWTH-2024-01907"
MAX_SOURCE_BYTES = 150 * 1024 * 1024
MAX_ENTRIES = 5000
MAX_HEADER_BYTES = 64 * 1024
ALLOWED_LABEL_HINTS = (
    "capacity", "capacit", "health", "soh", "degrad", "ageing",
    "aging", "dynamometer", "dynamo", "state_of_health",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256_of_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_csv_header(z, info):
    try:
        with z.open(info) as f:
            prefix = f.read(MAX_HEADER_BYTES)
        line = prefix.splitlines()[0].decode("utf-8-sig", errors="replace")
        return next(csv.reader([line]))
    except (IndexError, UnicodeError, csv.Error):
        return None


def scan_zip(source):
    require(source.is_file() and source.stat().st_size <= MAX_SOURCE_BYTES,
            "missing or unbounded source file")
    with zipfile.ZipFile(source) as z:
        records = [i for i in z.infolist() if not i.is_dir()]
        require(0 < len(records) <= MAX_ENTRIES, "unexpected ZIP item count")
        # Avoid zip-slip if extracted by others; this script never extracts.
        for entry in records:
            parts = entry.filename.replace("\\", "/").split("/")
            require(".." not in parts and not entry.filename.startswith("/"),
                    "unsafe ZIP path")
        suffix_counts = Counter(
            Path(x.filename).suffix.lower() for x in records
        )
        candidates = []
        # We only expose existing SOURCE filenames for research assets; no
        # content of the time series, license-holder information or precise
        # GPS coordinates is printed or exported.
        for info in records:
            name = Path(info.filename).name
            label_hint = any(h in name.casefold() for h in ALLOWED_LABEL_HINTS)
            suffix = Path(name).suffix.lower()
            headers = safe_csv_header(z, info) if suffix in {".csv", ".tsv"} else None
            candidates.append({
                "published_filename": name,
                "extension": suffix,
                "uncompressed_bytes": info.file_size,
                "csv_column_names_only": headers,
                "filename_capacity_hint": label_hint,
            })
        return {
            "status": "ORIGINAL_RWTH_ZIP_METADATA_ONLY",
            "source": SOURCE_URL,
            "doi": PUBLISHER_DOI,
            "downloaded_bytes": source.stat().st_size,
            "zip_sha256": sha256_of_file(source),
            "file_count": len(records),
            "extension_counts": dict(sorted(suffix_counts.items())),
            "files": candidates,
            "capacity_reference_measured_and_verified": False,
            "real_vehicle_identity_verified": False,
            "separate_development_holdout_verified": False,
            "battery_b_soh_model_scored": False,
            "battery_g6_accepted": False,
            "notes": [
                "Read original public nine-EV archive file inventory only.",
                "A filename mentioning capacity is NOT proof of independent capacity ground truth.",
                "Physical car identities, target measurement method, calendar dates and contamination still require inspection.",
                "No time-series rows, routes, raw telemetry, or original source files are uploaded.",
            ],
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    src, out = args.archive.resolve(), args.output.resolve()
    if not src.is_file() or src.suffix.lower() != ".zip" or src == out or out.exists():
        parser.error("source ZIP required; output must be a separate new JSON")
    try:
        report = scan_zip(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        print(f"PASS source metadata: {report['file_count']} source entries")
        print("ZIP SHA-256:", report["zip_sha256"])
        print("Capacity GT and G6 acceptance are NOT verified")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("SOURCE BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
