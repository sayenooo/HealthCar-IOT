"""Offline provenance gate for the published Cao et al. Zenodo 10656500 metadata.

Reads only a locally retrieved JSON metadata *record*; NEVER downloads 38 GB
archives, scores vehicles, infers timestamps, or claims external validation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

RECORD_ID = 10656500
RECORD_DOI = "10.5281/zenodo.10656500"
RECORD_URL = f"https://zenodo.org/records/{RECORD_ID}"
EXPECTED_MD5 = {
    "DTI.zip": "400135e26d8bac65cc171e63f71fd5dd",
    "GIS.zip": "2b4d5f9d0d045bbe5bb0318ea84f7e7e",
    "QAS_1.zip": "a3d3a182c7c82df26073a53f698148c8",
    "QAS_2.zip": "9183ff01f6cf3e187716ca3a2d7f6b53",
    "QAS_3.zip": "7cb6410cac2c44890eaccd9d594887bf",
    "QAS_4.zip": "d138ef98e2fb77c12afc88a6043e3be8",
    "QAS_5.zip": "f420b38bab7aca514ab834cbfa0010b8",
}
MAX_METADATA_BYTES = 2 * 1024 * 1024
HEX32 = re.compile(r"^[a-f0-9]{32}$")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate_record(record):
    """Validate Zenodo public metadata; no archive contents are read."""
    require(isinstance(record, dict), "metadata is not a JSON object")
    require(record.get("id") == RECORD_ID, "unexpected Zenodo record id")
    require(record.get("doi") == RECORD_DOI, "unexpected record DOI")
    metadata = record.get("metadata")
    require(isinstance(metadata, dict), "missing publisher metadata")
    title = metadata.get("title")
    require(isinstance(title, str) and
            "model-constrained deep learning" in title.casefold() and
            "fault diagnosis" in title.casefold(), "record title mismatch")
    files = record.get("files")
    require(isinstance(files, list) and len(files) == len(EXPECTED_MD5),
            "wrong number of publisher files")
    seen, summary = set(), []
    for item in files:
        require(isinstance(item, dict), "invalid file record")
        key = item.get("key")
        require(isinstance(key, str) and key in EXPECTED_MD5 and key not in seen,
                "unknown or duplicated file name")
        seen.add(key)
        checks = item.get("checksum")
        # Zenodo 2024 /api/records metadata is md5:<hex>; never treat it as a
        # content hash independently verified by our local runtime.
        require(isinstance(checks, str) and checks.startswith("md5:"),
                f"no publisher MD5 for {key}")
        digest = checks.removeprefix("md5:").casefold()
        require(bool(HEX32.fullmatch(digest)) and digest == EXPECTED_MD5[key],
                f"publisher checksum mismatch for {key}")
        size = item.get("size")
        require(type(size) is int and size > 0, f"invalid byte size for {key}")
        summary.append({"archive": key, "publisher_md5": digest,
                        "publisher_reported_bytes": size,
                        "downloaded": False, "archive_contents_verified": False})
    require(seen == set(EXPECTED_MD5), "missing pinned archive")
    license_data = metadata.get("license")
    if isinstance(license_data, dict):
        license_id = license_data.get("id")
    else:
        license_id = license_data
    require(isinstance(license_id, str) and license_id.strip(),
            "license identifier not established by Zenodo metadata")
    summary.sort(key=lambda x: x["archive"])
    return {
        "source": "Zenodo published record metadata only",
        "record_id": RECORD_ID,
        "doi": RECORD_DOI,
        "record_url": RECORD_URL,
        "zenodo_license_identifier": license_id,
        "license_terms_independently_assessed": False,
        "status": "METADATA_MATCHED_ARCHIVES_NOT_DOWNLOADED",
        "files": summary,
        "publisher_reported_total_bytes": sum(x["publisher_reported_bytes"] for x in summary),
        "publisher_reported_ev_count": 515,
        "publisher_reported_valid_entries": 18_200_000,
        "independent_archive_hashes_verified": False,
        "raw_tensors_inspected": False,
        "physical_ev_independence_verified": False,
        "label_type_and_fault_time_verified": False,
        "external_anomaly_model_scored": False,
        "battery_a_g6_accepted": False,
        "restrictions": [
            "DTI brand is previously inspected in HealthCar; do not relabel as unseen external cohort.",
            "Published author descriptions include four fault mechanisms but the public processed label encoding needs independent checking.",
            "Third-party curator reports 514 released vehicle folders, differing from the paper's 515; not re-audited here.",
            "The release's sample clock, physical units, fit-only preprocessing and service-event timing must be documented before a frozen transfer test.",
            "Checking a Zenodo metadata checksum does not mean downloading or hashing the 38 GB archive bytes.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-json", type=Path, required=True,
                        help="Downloaded metadata from https://zenodo.org/api/records/10656500")
    parser.add_argument("--output", type=Path, required=True,
                        help="New metadata-only audit JSON; refuse overwrite")
    args = parser.parse_args(argv)
    record_path = args.record_json.resolve()
    output = args.output.resolve()
    if (not record_path.is_file() or record_path.suffix.lower() != ".json"
            or record_path == output or output.exists()):
        parser.error("input must be an existing JSON; output must be new and separate")
    try:
        require(record_path.stat().st_size <= MAX_METADATA_BYTES,
                "metadata JSON unexpectedly large")
        raw = record_path.read_bytes()
        record = json.loads(raw)
        report = validate_record(record)
        report["retrieved_record_json_sha256"] = hashlib.sha256(raw).hexdigest()
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
        print(f"PASS: {len(report['files'])} pinned Zenodo file metadata entries")
        print("No raw archives downloaded / no EV faults scored / G6 acceptance unchanged")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
