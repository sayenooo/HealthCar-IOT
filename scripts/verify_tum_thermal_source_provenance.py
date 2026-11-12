"""Verify actual pinned TUM UDS Thermal source bytes, without assuming EV independence.

Checks the original HealthCar Thermal package archive and its four raw
CUPRA files against the source manifest. Writes only metadata.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

PACKAGE_SHA256 = "6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4"
PREFIX = "HealthCar_Thermal/"
SOURCE_REPO = "TUMFTM/electric-vehicle-uds-dataset"
PINNED_COMMIT = "6bac2936e280b2d7f45607e5cb624a18b41b3faa"
ASSETS = {
    "CUP2": ("e9d8419110ee32a202d1c66c048b850516bf636f587b6ff7401d9cdfcc4f69d2", 33653130),
    "CUP3": ("38efe95854cfcd4014c4b5d96168e7d3d6a419d1daf7a45468772ee14ba38e26", 8814552),
    "CUP4": ("258fad717246e0854ecff706d809749e007c636df7eefe023fbf7db0ea504b59", 44228022),
    "CUP5": ("d3f33e96fd490bbe39bbb7cabd002341a0d289a249e5d5fba3b34235bea1820d", 29807276),
}


def require(check, reason):
    if not check:
        raise ValueError(reason)


def hash_file(stream):
    digest = hashlib.sha256()
    while True:
        block = stream.read(1024 * 1024)
        if not block:
            return digest.hexdigest()
        digest.update(block)


def inspect_members(archive, expected=ASSETS):
    path = PREFIX + "data/source_manifest.json"
    manifest = json.loads(archive.read(path))
    require(type(manifest) is list and len(manifest) == len(expected),
            "unexpected Thermal source manifest shape/count")
    by_id = {}
    for record in manifest:
        require(type(record) is dict and set(record) ==
                {"asset_id", "path", "sha256", "bytes", "url"},
                "unknown Thermal source manifest fields")
        asset = record["asset_id"]
        require(type(asset) is str and asset in expected and asset not in by_id,
                "unknown or duplicate Thermal vehicle ID")
        sha, expected_bytes = expected[asset]
        require(record["path"] == f"data/raw/{asset}.parquet",
                "unexpected source path")
        require(record["sha256"] == sha and record["bytes"] == expected_bytes,
                "source manifest digest or size does not match pinned registry")
        expected_url = (f"https://media.githubusercontent.com/media/{SOURCE_REPO}/"
                        f"{PINNED_COMMIT}/data/uds_data/{asset}.parquet")
        require(record["url"] == expected_url,
                "source repository/commit/path mismatch")
        member = PREFIX + record["path"]
        entry = archive.getinfo(member)
        require(entry.file_size == expected_bytes, "source member byte count mismatch")
        with archive.open(member) as stream:
            actual = hash_file(stream)
        require(actual == sha, "source member SHA-256 mismatch")
        by_id[asset] = {
            "source_asset": asset,
            "raw_parquet_sha256": actual,
            "raw_parquet_bytes": entry.file_size,
            "physical_ev_independence_from_other_tum_papers": "UNVERIFIED",
            "battery_fault_event_labels": "NOT_ESTABLISHED",
        }
    require(set(by_id) == set(expected), "missing vehicle in manifest")
    return [by_id[asset] for asset in sorted(by_id)]


def verify(path, check_archive_digest=True, expected=ASSETS):
    if check_archive_digest:
        with path.open("rb") as stream:
            require(hash_file(stream) == PACKAGE_SHA256,
                    "outer research package SHA-256 differs from original pin")
    with zipfile.ZipFile(path) as archive:
        assets = inspect_members(archive, expected)
    return {
        "status": "FOUR_TUM_SOURCE_BYTES_VERIFIED",
        "source_repo": SOURCE_REPO,
        "source_commit": PINNED_COMMIT,
        "original_package_sha256": PACKAGE_SHA256 if check_archive_digest else None,
        "original_outer_package_verified": check_archive_digest,
        "assets": assets,
        "physical_tum_cross_paper_overlap": "UNVERIFIED",
        "independent_ev_battery_validation": False,
        "existing_thermal_models_changed": False,
        "notes": [
            "The four datasets are original HeatCar Thermal assets CUP2-CUP5, not a new battery cohort.",
            "Related TUM Bilfinger 2024/2025/2026 releases include repeated vehicle recordings; "
            "the physical crosswalk to CUP2-CUP5 was not demonstrated.",
            "TUM 2025 describes one VW ID.3 with defective cell; no dated prospective onset "
            "or independent held-out HealthCar Battery A score was established.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    src, out = args.archive.resolve(), args.output.resolve()
    if not src.is_file() or src.suffix.lower() != ".zip" or src == out or out.exists():
        parser.error("original ZIP must exist and output must be new and distinct")
    try:
        report = verify(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as fp:
            json.dump(report, fp, indent=2, sort_keys=True, allow_nan=False)
            fp.write("\n")
    except (ValueError, OSError, KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 1
    print("PASS: four original Thermal source members; external EV acceptance remains false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
