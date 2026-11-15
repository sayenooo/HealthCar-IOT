"""Guardrails for source-specific brand3 original-archive development checkpoint.

Ordinary pytest does not download any data and does not fit a model.
Set HEALTHCAR_BRAND3_TAR_DIR to an approved original archive directory
to opt into the real 55 MB original-source integration test.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fit_battery_v11_brand3_public_only.py"
spec = importlib.util.spec_from_file_location("brand3_partial", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_real_frozen_brand3_selection_and_normal_calibration():
    spec, choice, frame, fit, cal = mod.canonical_plan()
    assert choice["method"] == "combined__logistic"
    assert len(frame) == 100 and frame.car.nunique() == 100
    assert len(fit) == 68 and len(cal) == 32
    assert int((fit.label == 1).sum()) == 9
    assert int((cal.label == 1).sum()) == 0
    assert mod.id_hash(cal.car) == mod.CALIBRATION_SHA256
    assert spec["protocol"]["seed"] == 20261114


def test_original_one_public_archive_metadata_pinned():
    record = mod.original_manifest_record()
    assert record == {
        "name": "battery_brand3.tar.gz",
        "size": 55469605,
        "md5": "038e953f199bc86f356e03c88098df99",
        "url": "https://ndownloader.figshare.com/files/41519169",
    }


def test_plan_only_never_opens_archive_or_trains(monkeypatch, capsys):
    monkeypatch.setattr(
        mod, "fit_profile", lambda *a, **k: pytest.fail("fit called in plan-only"))
    monkeypatch.setattr(
        mod, "verified_original", lambda *a, **k: pytest.fail("raw file opened"))
    assert mod.main(["--plan-only"]) == 0
    outcome = json.loads(capsys.readouterr().out)
    assert outcome["status"] == "BRAND3_ORIGINAL_PUBLIC_ARCHIVE_PLAN_NO_MODEL"
    assert outcome["fit_evs"] == 68
    assert outcome["calibration_evs"] == 32
    assert outcome["independent_fault_validation"] is False


def test_existing_model_folder_refused_without_overwrite(tmp_path):
    out = tmp_path / "previous_candidate"
    out.mkdir()
    secret = out / "KEEP_ME.txt"
    secret.write_text("preserve", encoding="utf-8")
    with pytest.raises(mod.FinalFitError, match="existing"):
        mod.build(out, tmp_path / "originals")
    assert secret.read_text(encoding="utf-8") == "preserve"


def test_source_missing_cannot_verify_original(tmp_path):
    with pytest.raises(mod.FinalFitError, match="source directory"):
        mod.verified_original(tmp_path / "not_present")
    missing = tmp_path / "empty"
    missing.mkdir()
    with pytest.raises(mod.FinalFitError, match="original brand3 archive"):
        mod.verified_original(missing)


def test_project_folder_never_receives_model_binary(tmp_path):
    out = mod.PROJECT / "untracked_never_create_brand3_candidate"
    assert not out.exists()
    with pytest.raises(mod.FinalFitError, match="outside repository"):
        mod.build(out, tmp_path / "originals")
    assert not out.exists()


def test_download_only_one_pinned_brand3_source_and_no_manifest_on_fit_failure(
        tmp_path, monkeypatch):
    calls = []
    def fake_download(root, requested):
        calls.append([x["name"] for x in requested])
    monkeypatch.setattr(mod, "fetch_to_directory", fake_download)
    monkeypatch.setattr(mod, "verified_original", lambda _: {
        "filename": mod.ARCHIVE, "bytes": mod.ORIGINAL_ARCHIVE_BYTES,
        "original_publisher_md5_verified": True, "sha256": "0" * 64,
    })
    def fail_after_download(*args, **kwargs):
        raise RuntimeError("injected fit failure")
    monkeypatch.setattr(mod, "fit_profile", fail_after_download)
    out = tmp_path / "new_candidate"
    with pytest.raises(RuntimeError, match="injected fit failure"):
        mod.build(out, tmp_path / "just_brand3_archive", download=True)
    assert calls == [["battery_brand3.tar.gz"]]
    assert not (out / "manifest.json").exists()


def test_scientifically_forged_partial_receipt_rejected_before_any_joblib(tmp_path):
    out = tmp_path / "forgery"
    out.mkdir()
    (out / "manifest.json").write_text(json.dumps({
        "schema_version": mod.SCHEMA, "status": mod.STATUS,
        "full_three_profile_fit": True,
        "independent_physical_ev_fault_validation": False,
        "external_fault_evs_scored": 0,
        "g5_full_acceptance": False, "g6_independent_ev_acceptance": False,
        "production_enabled": False,
    }), encoding="utf-8")
    with pytest.raises(mod.FinalFitError, match="scope"):
        mod.inspect_receipt(out, tmp_path / "raw")


def test_calibration_score_32_element_hash_is_byte_bound():
    scores = np.linspace(0.1, 0.9, 32, dtype=np.float64).tolist()
    original = mod.score_sha256(scores)
    assert len(original) == 64
    scores[0] += .0001
    assert mod.score_sha256(scores) != original
    assert np.isfinite(mod.cut(scores))


def test_real_frozen_public_brand3_fit_only_when_original_is_supplied(tmp_path):
    """Opt-in integration test, NEVER confused with independent new EV test."""
    root = os.environ.get("HEALTHCAR_BRAND3_TAR_DIR")
    if not root:
        pytest.skip("set HEALTHCAR_BRAND3_TAR_DIR to verified original tar.gz folder")
    raw = Path(root)
    mod.verified_original(raw)
    out = tmp_path / "brand3_verified_frozen_dev"
    result = mod.build(out, raw)
    assert result["status"] == "BRAND3_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED"
    assert result["source_development_evs"] == 100
    assert result["training_evs"] == 68
    assert result["independent_fault_validation"] is False
    assert mod.inspect_receipt(out, raw) == result
    payload = out / "brand3_development_candidate.joblib"
    with payload.open("ab") as target:
        target.write(b"tamper")
    with pytest.raises(mod.FinalFitError, match="missing/changed"):
        mod.inspect_receipt(out, raw)


@pytest.mark.parametrize("tampered", [
    '{"status":"BLOCKED","status":"BRAND3_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY"}',
    '{"status":"BRAND3_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY","nested":{"x":1,"x":2}}',
    '{"status":"BRAND3_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY","value":NaN}',
    '{"status":"BRAND3_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY","value":Infinity}',
    '{"status":"BRAND3_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY","value":-Infinity}',
])
def test_ambiguous_saved_brand3_manifest_rejected_before_unpickling(
        tmp_path, monkeypatch, tampered):
    out = tmp_path / "suspicious_receipt"
    out.mkdir()
    (out / "manifest.json").write_text(tampered, encoding="utf-8")
    monkeypatch.setattr(mod.joblib, "load", lambda *_: pytest.fail("untrusted model loaded"))
    with pytest.raises(mod.FinalFitError, match="duplicate|nonfinite"):
        mod.inspect_receipt(out, tmp_path / "raw")
