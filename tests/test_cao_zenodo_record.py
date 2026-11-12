"""Synthetic-record QA only: no 38 GB archives or vehicle labels."""
import copy
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_cao_zenodo_record import EXPECTED_MD5, validate_record

SCRIPT = ROOT / "scripts" / "audit_cao_zenodo_record.py"


def synthetic_record():
    return {
        "id": 10656500,
        "doi": "10.5281/zenodo.10656500",
        "metadata": {
            "title": "Model-Constrained Deep Learning for Online Fault Diagnosis in Li-ion Batteries over Stochastic Conditions",
            "license": {"id": "cc-by-4.0"},
        },
        "files": [
            {"key": key, "checksum": "md5:" + checksum, "size": 12345}
            for key, checksum in EXPECTED_MD5.items()
        ],
    }


def test_full_public_metadata_does_not_equal_independent_ev_acceptance():
    report = validate_record(synthetic_record())
    assert len(report["files"]) == 7
    assert report["status"] == "METADATA_MATCHED_ARCHIVES_NOT_DOWNLOADED"
    assert report["publisher_reported_ev_count"] == 515
    assert report["independent_archive_hashes_verified"] is False
    assert report["raw_tensors_inspected"] is False
    assert report["external_anomaly_model_scored"] is False
    assert report["battery_a_g6_accepted"] is False
    assert all(item["downloaded"] is False for item in report["files"])
    assert all(item["archive_contents_verified"] is False for item in report["files"])
    assert "DTI" in " ".join(report["restrictions"])


@pytest.mark.parametrize("modify", [
    lambda rec: rec.update(id=10656501),
    lambda rec: rec.update(doi="10.5281/zenodo.999"),
    lambda rec: rec["files"].pop(),
    lambda rec: rec["files"].append(copy.deepcopy(rec["files"][0])),
    lambda rec: rec["files"][0].update(key="surprise.zip"),
    lambda rec: rec["files"][0].update(checksum="md5:" + "0" * 32),
    lambda rec: rec["files"][0].update(checksum="sha256:" + "0" * 64),
    lambda rec: rec["files"][0].update(size=0),
    lambda rec: rec["files"][0].update(size=True),
    lambda rec: rec["metadata"].update(license=None),
    lambda rec: rec["metadata"].update(title="Unrelated battery data"),
])
def test_fail_closed_on_unexpected_zenodo_metadata(modify):
    record = synthetic_record()
    modify(record)
    with pytest.raises(ValueError):
        validate_record(record)


def test_cli_writes_small_metadata_only_manifest_and_preserves_source(tmp_path):
    original = tmp_path / "zenodo_record.json"
    output = tmp_path / "qc.json"
    original.write_text(json.dumps(synthetic_record()))
    before = original.read_bytes()
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--record-json", str(original),
         "--output", str(output)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    audit = json.loads(output.read_text())
    assert audit["status"] == "METADATA_MATCHED_ARCHIVES_NOT_DOWNLOADED"
    assert len(audit["retrieved_record_json_sha256"]) == 64
    assert audit["battery_a_g6_accepted"] is False
    assert original.read_bytes() == before
    assert output.stat().st_size < 10000


def test_cli_never_overwrites_source_or_report(tmp_path):
    original = tmp_path / "zenodo_record.json"
    original.write_text(json.dumps(synthetic_record()))
    original_bytes = original.read_bytes()
    same = subprocess.run(
        [sys.executable, str(SCRIPT), "--record-json", str(original),
         "--output", str(original)], capture_output=True, text=True,
    )
    assert same.returncode != 0
    assert original.read_bytes() == original_bytes
    output = tmp_path / "already_exists.json"
    output.write_text("DO_NOT_CHANGE")
    attempt = subprocess.run(
        [sys.executable, str(SCRIPT), "--record-json", str(original),
         "--output", str(output)], capture_output=True, text=True,
    )
    assert attempt.returncode != 0
    assert output.read_text() == "DO_NOT_CHANGE"


def test_missing_or_oversized_metadata_is_blocked(tmp_path):
    output = tmp_path / "report.json"
    missing = subprocess.run(
        [sys.executable, str(SCRIPT), "--record-json", str(tmp_path / "missing.json"),
         "--output", str(output)], capture_output=True, text=True,
    )
    assert missing.returncode != 0
    original = tmp_path / "large.json"
    original.write_bytes(b" " * (2 * 1024 * 1024 + 1))
    too_big = subprocess.run(
        [sys.executable, str(SCRIPT), "--record-json", str(original),
         "--output", str(output)], capture_output=True, text=True,
    )
    assert too_big.returncode != 0
    assert not output.exists()
