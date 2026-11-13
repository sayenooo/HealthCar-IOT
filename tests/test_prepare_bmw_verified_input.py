"""Synthetic original-package preparation and new-input replay smoke tests."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import prepare_bmw_verified_input as prep
import run_bmw_new_input as incoming
from healthcar.bmw_raw_windows import (
    audit_original_bmw_zip, git_blob_sha1, RawWindowError,
)
from test_bmw_raw_windows import raw_source
from test_g5_bmw_new_input import TRIP, synthetic_model_loader


def test_derive_verifiable_completed_windows_and_drop_partial_tail():
    original = raw_source(samples=299)
    rows, audit = prep.derive_complete_windows(
        original, TRIP, git_blob_sha1(original), 299,
    )
    assert len(rows) == 2
    assert [r["window_end_s"] for r in rows] == [10., 20.]
    assert [r["voltage_v"] for r in rows] == [390., 395.]
    assert audit["matched_submitted_windows"] == 2
    assert audit["verified_original_raw_sample_rows"] == 299
    assert audit["verified_original_complete_10s_windows"] == 2


def test_wrong_original_blob_blocks_preparation_before_writing():
    source = raw_source()
    with pytest.raises(prep.PreparationError, match="Git blob"):
        prep.derive_complete_windows(source, TRIP, "0" * 40, 300)


def test_synthetic_source_zip_to_generated_csv_to_frozen_runtime(
    monkeypatch, tmp_path
):
    """Mocked model only; raw parser + ZIP integrity + stateful runtime are real."""
    source = raw_source()
    sha = git_blob_sha1(source)
    zpath = tmp_path / "synthetic_bmw.zip"
    model = b"synthetic-frozen-model-only-DO-NOT-DESERIALIZE"
    with ZipFile(zpath, "w") as z:
        z.writestr(f"HealthCar_Battery/data/raw/{TRIP}.csv", source)
        z.writestr(f"HealthCar_Battery/results/models/{TRIP}.joblib", model)
        z.writestr("HealthCar_Battery/EVIDENCE_SHA256.json",
                   json.dumps({f"results/models/{TRIP}.joblib":
                               hashlib.sha256(model).hexdigest()}))
    zip_hash = hashlib.sha256(zpath.read_bytes()).hexdigest()
    repo = tmp_path / "synthetic_repo"
    (repo / "components").mkdir(parents=True)
    (repo / "components" / "research_packages.json").write_text(
        json.dumps({"packages": {"battery": {"sha256": zip_hash}}})
    )
    monkeypatch.setattr(prep, "ROOT", repo)
    monkeypatch.setattr(prep, "BMW", {TRIP: (sha, 300)})
    monkeypatch.setattr(incoming, "ROOT", repo)
    monkeypatch.setattr(incoming, "BMW", {TRIP: (sha, 300)})

    generated = tmp_path / "generated"
    receipt = prep.prepare(zpath, TRIP, generated)
    assert receipt["status"] == "passed"
    assert receipt["source_lineage_verified"] is True
    assert receipt["complete_windows_exported"] == 3
    assert receipt["discarded_incomplete_raw_samples"] == 0
    assert receipt["independent_physical_ev_acceptance"] is False

    manifest = generated / "manifest.json"
    source_csv = generated / "completed_windows.csv"
    assert (incoming.load_manifest(manifest, {"battery": {"sha256": zip_hash}})
            ["input_sha256"] == hashlib.sha256(source_csv.read_bytes()).hexdigest())
    # The source verifier checks the same immutable ZIP independently of the
    # model loader; no synthetic serialized model is deserialized.
    actual = incoming.run_batch(
        manifest, source_csv, zpath, tmp_path / "inference",
        loader=synthetic_model_loader, verify_raw_windows=True,
        raw_verifier=audit_original_bmw_zip,
    )
    assert actual["input_means_raw_sample_provenance_verified"] is True
    assert actual["raw_source_window_audit"]["matched_submitted_windows"] == 3
    assert actual["records"] == 3
    assert (actual["available"], actual["unavailable"]) == (2, 1)
    assert actual["g5_full_acceptance"] is False
    assert actual["g6_independent_ev_acceptance"] is False
    assert actual["source_asset_id_unverified"] is True
    with pytest.raises(prep.PreparationError, match="fresh output"):
        prep.prepare(zpath, TRIP, generated)


def test_corrupt_synthetic_source_zip_never_emits_completed_input(
    monkeypatch, tmp_path
):
    zpath = tmp_path / "bad_source.zip"
    zpath.write_bytes(b"not-approved")
    repo = tmp_path / "repo"
    (repo / "components").mkdir(parents=True)
    (repo / "components" / "research_packages.json").write_text(
        json.dumps({"packages": {"battery": {"sha256": "a" * 64}}})
    )
    monkeypatch.setattr(prep, "ROOT", repo)
    with pytest.raises(prep.PreparationError, match="missing/modified"):
        prep.prepare(zpath, TRIP, tmp_path / "uncreated")
    assert not (tmp_path / "uncreated").exists()
