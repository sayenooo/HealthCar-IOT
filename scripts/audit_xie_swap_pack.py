"""Non-identifying read-only QA of the open Xie swappable-pack fault pilot.

DO NOT interpret pack-swap service data as passenger-EV BMS generalization.
No model training, failure-probability estimation or independent vehicle acceptance.
Requires libarchive-c only when reading the original DataForPub.rar.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

RECORD_URL = "https://zenodo.org/records/18328701"
ARCHIVE_MD5 = "321f9cef9bba62d00a9092a40c089977"
# Xie et al.'s code: 1 micro-short, 2 low capacity, 3 high SOC, 4 low SOC, 5 normal.
CODES = {1, 2, 3, 4, 5}
DATA_PREFIX = "predefinedDataset/data/"
LABEL_SUFFIX = "predefinedDataset/processedData/predefined_device_records.csv"
MAX_RAW_CSV = 10 * 1024 * 1024
MAX_LABEL_CSV = 20 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path, block=1024 * 1024):
    md5, sha = hashlib.md5(), hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(block), b""):
            md5.update(chunk)
            sha.update(chunk)
    return md5.hexdigest(), sha.hexdigest()


def rows_from_bytes(data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("non-UTF-8 pilot CSV") from exc
    reader = csv.DictReader(io.StringIO(text))
    require(reader.fieldnames is not None and len(reader.fieldnames) > 0,
            "CSV missing header")
    require(len(set(reader.fieldnames)) == len(reader.fieldnames), "duplicate CSV columns")
    require(not any(not h.strip() for h in reader.fieldnames), "blank CSV column")
    return reader


def read_member(entry, limit):
    parts = []
    size = 0
    for block in entry.get_blocks():
        size += len(block)
        require(size <= limit, "one pilot CSV exceeded its bounded size")
        parts.append(block)
    return b"".join(parts)


def _scan_device(data):
    reader = rows_from_bytes(data)
    headers = set(reader.fieldnames)
    require("dateTime" in headers, "pilot device lacks dateTime")
    volts = sorted(k for k in headers if re.fullmatch(r"batCoreVoltage(?:[1-9]|1[0-9]|20)", k))
    require(16 <= len(volts) <= 20, "pilot device lacks expected 16-20 cell-voltage columns")
    counts = Counter()
    last_t = None
    for row in reader:
        counts["records"] += 1
        require(None not in row, "malformed CSV row")
        clock = (row.get("dateTime") or "").strip()
        try:
            t = float(clock)
        except ValueError:
            t = float("nan")
        if not math.isfinite(t):
            counts["bad_timestamp"] += 1
        else:
            if last_t is not None and t < last_t:
                counts["out_of_order"] += 1
            last_t = t
        for column in volts:
            val = (row.get(column) or "").strip()
            if not val:
                counts["missing_cell_voltage"] += 1
                continue
            try:
                x = float(val)
            except ValueError:
                x = float("nan")
            if not math.isfinite(x):
                counts["invalid_cell_voltage"] += 1
            elif x == 0:
                counts["zero_cell_voltage"] += 1
            else:
                counts["nonzero_cell_voltage"] += 1
                if x < 2500 or x > 3630:
                    # The paper's range is descriptive, not a hard fault rule.
                    counts["outside_paper_voltage_range"] += 1
    require(counts["records"] > 0, "empty pilot device CSV")
    return counts


def _scan_labels(data):
    reader = rows_from_bytes(data)
    require({"filename", "device_label"}.issubset(reader.fieldnames),
            "pilot label table missing filename/device_label")
    device_codes = defaultdict(set)
    label_rows = 0
    for row in reader:
        require(None not in row, "malformed pilot label CSV")
        name = (row.get("filename") or "").strip()
        label = (row.get("device_label") or "").strip()
        require(name and name.casefold().endswith(".csv") and
                name.replace("\\", "/").split("/")[-1] == name and
                label in {"1", "2", "3", "4", "5"},
                "invalid pilot label row")
        device_codes[name[:-4]].add(int(label))
        label_rows += 1
    require(label_rows > 0, "empty pilot label table")
    return label_rows, device_codes


def audit_entries(entries, *, archive_sha256=None, checksum_verified=False):
    """Audit (archive-member-name, member-bytes) tuples without exposing identifiers."""
    devices = {}
    label_data = None
    for name, data in entries:
        normalized = name.replace("\\", "/")
        if normalized.endswith(LABEL_SUFFIX):
            require(label_data is None, "duplicate pilot label table")
            label_data = data
        elif DATA_PREFIX in normalized and normalized.endswith(".csv"):
            suffix = normalized.split(DATA_PREFIX, 1)[1]
            require("/" not in suffix and suffix, "unexpected nested pilot data file")
            stem = suffix[:-4]
            require(stem not in devices, "duplicate pilot device CSV")
            devices[stem] = _scan_device(data)
    require(label_data is not None, "pilot label table missing")
    label_rows, labels = _scan_labels(label_data)
    observed = set(devices)
    labeled = set(labels)
    normal = 0
    positives = 0
    multilabel = 0
    class_counts = Counter()
    for codes in labels.values():
        if codes == {5}:
            normal += 1
        elif 5 in codes:
            raise ValueError("normal and non-normal codes on same device")
        else:
            positives += 1
            if len(codes) > 1:
                multilabel += 1
        for code in codes:
            class_counts[str(code)] += 1
    quality = Counter()
    for counts in devices.values():
        quality.update(counts)
    # Do not emit raw member names, source identifiers, VINs or timestamps.
    return {
        "candidate": "Xie et al. Zenodo swappable LFP pack pilot",
        "source_url": RECORD_URL,
        "source_archive_sha256": archive_sha256,
        "publisher_archive_md5_verified": checksum_verified,
        "domain": "swappable battery packs (not established passenger EVs)",
        "label_type": "author / engineer classified codes; enriched pilot selection",
        "label_codes": {
            "1": "micro short circuit",
            "2": "low capacity",
            "3": "high relative SOC",
            "4": "low relative SOC",
            "5": "normal",
        },
        "pilot_csv_devices": len(devices),
        "label_table_rows": label_rows,
        "distinct_labeled_devices": len(labels),
        "labeled_devices_without_csv": len(labeled - observed),
        "csv_devices_without_label": len(observed - labeled),
        "normal_only_devices": normal,
        "devices_with_non_normal_code": positives,
        "multiple_fault_class_devices": multilabel,
        "devices_per_code": dict(sorted(class_counts.items())),
        "raw_quality_counters": dict(sorted(quality.items())),
        "status": "PILOT_METADATA_QC" if observed == labeled else "INCOMPLETE_SOURCE_PAIRING",
        "independent_passenger_ev_test": False,
        "independent_fault_outcomes_validated": False,
        "real_fleet_fault_prevalence_estimated": False,
        "battery_g6_acceptance_changed": False,
        "notes": [
            "Normal/abnormal pilot selection is enriched, so class frequency is not fleet prevalence.",
            "High/low SoC codes denote within-pack imbalance, not proven physical cell failures.",
            "No NC2023 overlap or independence claim is possible without physical source linkage.",
            "No frozen HealthCar model was scored or fit.",
        ],
    }


def iter_rar_entries(path):
    try:
        import libarchive
    except ImportError as exc:
        raise ValueError("RAR reading requires libarchive-c and libarchive system library") from exc
    with libarchive.file_reader(str(path)) as archive:
        for entry in archive:
            name = entry.pathname.replace("\\", "/")
            if name.endswith(LABEL_SUFFIX):
                yield name, read_member(entry, MAX_LABEL_CSV)
            elif DATA_PREFIX in name and name.endswith(".csv"):
                yield name, read_member(entry, MAX_RAW_CSV)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True,
                        help="Unmodified, openly released Xie DataForPub.rar")
    parser.add_argument("--output", type=Path, required=True,
                        help="New aggregate-only JSON report; will not overwrite")
    args = parser.parse_args(argv)
    archive, output = args.archive.resolve(), args.output.resolve()
    if not archive.is_file() or archive.suffix.lower() != ".rar":
        parser.error("archive must be an existing RAR")
    if output == archive or output.exists() or output.is_relative_to(archive.parent):
        parser.error("output must be new, outside the directory containing the original archive")
    try:
        md5, sha256 = digest(archive)
        require(md5 == ARCHIVE_MD5, "RAR MD5 disagrees with publisher Zenodo record")
        report = audit_entries(iter_rar_entries(archive),
                               archive_sha256=sha256, checksum_verified=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2, allow_nan=False)
            file.write("\n")
        print("Xie pilot metadata-QC complete: " + str(output))
        print("G6 independent passenger EV acceptance: false")
        return 0
    except (OSError, ValueError, csv.Error) as exc:
        print("Xie pilot audit BLOCKED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
