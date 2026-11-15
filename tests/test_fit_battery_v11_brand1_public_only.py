"""Guardrails for source-specific brand1 original-archive development checkpoint.

Ordinary pytest does not download any data and does not fit a model.
Set HEALTHCAR_BRAND1_TAR_DIR to an approved original archive directory
to opt into the real 55 MB original-source integration test.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fit_battery_v11_brand1_public_only.py"
spec = importlib.util.spec_from_file_location("brand1_partial", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_real_frozen_brand1_selection_and_normal_calibration():
    spec, choice, frame, fit, cal = mod.canonical_plan()
    assert choice["method"] == "combined__logistic"
    assert len(frame) == 198 and frame.car.nunique() == 100
    assert len(fit) == 139 and len(cal) == 59
    assert int((fit.label == 1).sum()) == 30
    assert int((cal.label == 1).sum()) == 0
    assert mod.id_hash(cal.car) == mod.CALIBRATION_SHA256
    assert spec["protocol"]["seed"] == 20261114


def test_original_one_public_archive_metadata_pinned():
    record = mod.original_manifest_record()
    assert record == {
        "name": "battery_brand1.tar.gz",
        "size": 1191991306,
        "md5": "8d32af34063c0475587c07f6021861a1",
        "url": "https://ndownloader.figshare.com/files/41520222",
    }


def test_plan_only_never_opens_archive_or_trains(monkeypatch, capsys):
    monkeypatch.setattr(
        mod, "fit_profile", lambda *a, **k: pytest.fail("fit called in plan-only"))
    monkeypatch.setattr(
        mod, "verified_original", lambda *a, **k: pytest.fail("raw file opened"))
    assert mod.main(["--plan-only"]) == 0
    outcome = json.loads(capsys.readouterr().out)
    assert outcome["status"] == "BRAND1_ORIGINAL_PUBLIC_ARCHIVE_PLAN_NO_MODEL"
    assert outcome["fit_evs"] == 139
    assert outcome["calibration_evs"] == 59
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
    with pytest.raises(mod.FinalFitError, match="original brand1 archive"):
        mod.verified_original(missing)


def test_project_folder_never_receives_model_binary(tmp_path):
    out = mod.PROJECT / "untracked_never_create_brand1_candidate"
    assert not out.exists()
    with pytest.raises(mod.FinalFitError, match="outside repository"):
        mod.build(out, tmp_path / "originals")
    assert not out.exists()


def test_download_only_one_pinned_brand1_source_and_no_manifest_on_fit_failure(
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
        mod.build(out, tmp_path / "just_brand1_archive", download=True)
    assert calls == [["battery_brand1.tar.gz"]]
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
    scores = np.linspace(0.1, 0.9, 59, dtype=np.float64).tolist()
    original = mod.score_sha256(scores)
    assert len(original) == 64
    scores[0] += .0001
    assert mod.score_sha256(scores) != original
    assert np.isfinite(mod.cut(scores))


def test_real_frozen_public_brand1_fit_only_when_original_is_supplied(tmp_path):
    """Opt-in integration test, NEVER confused with independent new EV test."""
    root = os.environ.get("HEALTHCAR_BRAND1_TAR_DIR")
    if not root:
        pytest.skip("set HEALTHCAR_BRAND1_TAR_DIR to verified original tar.gz folder")
    raw = Path(root)
    mod.verified_original(raw)
    out = tmp_path / "brand1_verified_frozen_dev"
    result = mod.build(out, raw)
    assert result["status"] == "BRAND1_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED"
    assert result["source_development_evs"] == 198
    assert result["training_evs"] == 139
    assert result["independent_fault_validation"] is False
    assert mod.inspect_receipt(out, raw) == result
    payload = out / "brand1_development_candidate.joblib"
    with payload.open("ab") as target:
        target.write(b"tamper")
    with pytest.raises(mod.FinalFitError, match="missing/changed"):
        mod.inspect_receipt(out, raw)


def test_original_brand1_publisher_identity_and_scope():
    assert mod.SOURCE == "brand1"
    assert mod.METHOD == "combined__et"
    assert mod.ORIGINAL_ARCHIVE_BYTES == 1191991306
    assert mod.ORIGINAL_ARCHIVE_MD5 == "8d32af34063c0475587c07f6021861a1"
    assert mod.ORIGINAL_BRAND1_SHA256 == (
        "116e253a9da82722184d2dfe4218c0f2f3ff099fde5086d678f70f5f2051b31c")
    assert mod.CALIBRATION_SHA256 == (
        "446252799438b54a41cc4d6153d83699eb10d121f89cc44c192deeb9b418cdd3")
    assert mod.SCHEMA != "healthcar.battery.v11.final_development_candidate.v1"


@pytest.mark.parametrize("tampered", [
    '{"status": "BLOCKED", "status": "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY"}',
    '{"status": "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY", "sub": {"x":1,"x":2}}',
    '{"status": "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY", "scalar": NaN}',
    '{"status": "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY", "scalar": Infinity}',
    '{"status": "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY", "scalar": -Infinity}',
])
def test_ambiguous_saved_brand1_model_receipt_rejected(tmp_path, tampered, monkeypatch):
    dest = tmp_path / "forged_brand1_receipt"
    dest.mkdir()
    (dest / "manifest.json").write_text(tampered, encoding="utf-8")
    monkeypatch.setattr(mod.joblib, "load", lambda *_: pytest.fail("untrusted model load"))
    with pytest.raises(mod.FinalFitError, match="duplicate|nonfinite"):
        mod.inspect_receipt(dest, tmp_path / "raw")


def test_brand1_json_strict_guard_accepts_unique_finite_keys():
    assert mod.reject_json_duplicate_keys([("status", "development"), ("n", 59)]) == {
        "status": "development", "n": 59}
    with pytest.raises(mod.FinalFitError, match="duplicate"):
        mod.reject_json_duplicate_keys([("status", "failed"), ("status", "passed")])
    with pytest.raises(mod.FinalFitError, match="nonfinite"):
        mod.reject_json_nonfinite("NaN")
