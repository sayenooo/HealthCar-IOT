"""Synthetic provenance fixtures only; no original EV raw telemetry in CI."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify_tum_thermal_source_provenance import (
    PREFIX, PINNED_COMMIT, SOURCE_REPO, inspect_members, verify,
)


def sample_zip(tmp_path, *, perturb=None):
    payloads = {"CUP2": b"fake-CUP2-parquet", "CUP3": b"fake-CUP3-parquet"}
    expected = {a: (hashlib.sha256(raw).hexdigest(), len(raw))
                for a, raw in payloads.items()}
    entries = [{
        "asset_id": a,
        "path": f"data/raw/{a}.parquet",
        "sha256": digest,
        "bytes": size,
        "url": (f"https://media.githubusercontent.com/media/{SOURCE_REPO}/"
                f"{PINNED_COMMIT}/data/uds_data/{a}.parquet"),
    } for a, (digest, size) in expected.items()]
    if perturb:
        perturb(entries, payloads)
    path = tmp_path / "fixture.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(PREFIX + "data/source_manifest.json", json.dumps(entries))
        for asset, raw in payloads.items():
            z.writestr(PREFIX + f"data/raw/{asset}.parquet", raw)
    return path, expected


def test_members_verify_exact_source_hash_and_urls_without_ev_acceptance(tmp_path):
    path, expected = sample_zip(tmp_path)
    with zipfile.ZipFile(path) as z:
        records = inspect_members(z, expected)
    assert [r["source_asset"] for r in records] == ["CUP2", "CUP3"]
    assert all(r["physical_ev_independence_from_other_tum_papers"] == "UNVERIFIED"
               for r in records)
    report = verify(path, check_archive_digest=False, expected=expected)
    assert report["independent_ev_battery_validation"] is False
    assert report["physical_tum_cross_paper_overlap"] == "UNVERIFIED"
    assert report["existing_thermal_models_changed"] is False


def test_original_package_hash_enforced_by_default(tmp_path):
    path, expected = sample_zip(tmp_path)
    with pytest.raises(ValueError, match="outer research package SHA-256"):
        verify(path)


@pytest.mark.parametrize(("mutator", "message"), [
    (lambda entries, data: entries[0].update(sha256="0" * 64), "digest or size"),
    (lambda entries, data: entries[0].update(bytes=5), "digest or size"),
    (lambda entries, data: entries[0].update(url="https://other.example/data.parquet"), "source repository"),
    (lambda entries, data: entries[0].update(path="data/raw/CUP3.parquet"), "source path"),
    (lambda entries, data: entries[0].update(asset_id="UNKNOWN"), "vehicle ID"),
    (lambda entries, data: entries[0].update(extra="do not trust"), "manifest fields"),
    (lambda entries, data: data.update(CUP2=b"tampered"), "member byte count"),
])
def test_manifest_mismatch_or_tampering_is_blocked(tmp_path, mutator, message):
    path, expected = sample_zip(tmp_path, perturb=mutator)
    with zipfile.ZipFile(path) as z:
        with pytest.raises(ValueError, match=message):
            inspect_members(z, expected)


def test_same_byte_length_corruption_detected(tmp_path):
    def change(entries, files):
        files["CUP2"] = files["CUP2"].replace(b"CUP2", b"ABCD")
    path, expected = sample_zip(tmp_path, perturb=change)
    with zipfile.ZipFile(path) as z:
        with pytest.raises(ValueError, match="source member SHA-256 mismatch"):
            inspect_members(z, expected)


def test_duplicate_vehicle_is_rejected(tmp_path):
    def duplicate(entries, files):
        entries[1] = dict(entries[0])
    path, expected = sample_zip(tmp_path, perturb=duplicate)
    with zipfile.ZipFile(path) as z:
        with pytest.raises(ValueError, match="duplicate"):
            inspect_members(z, expected)
