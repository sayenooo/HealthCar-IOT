"""Synthetic guardrails only: NO real model fit, source download or EV test."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/verify_battery_v11_three_source_development.py"
spec = importlib.util.spec_from_file_location("three_source_dev", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def fixture(tmp_path, monkeypatch):
    outputs = {}
    for key in mod.PROFILES:
        p = tmp_path / ("model_" + key)
        p.mkdir()
        (p / "manifest.json").write_text(json.dumps({
            "independent_physical_ev_fault_validation": False,
            "g5_full_acceptance": False,
            "g6_independent_ev_acceptance": False,
            "external_fault_evs_scored": 0,
        }), encoding="utf-8")
        outputs[key] = p
    # Original brand1 and brand3 archives MAY be stored in the same folder.
    raw = tmp_path / "two_original_tarballs"
    raw.mkdir()
    sources = {"brand1": raw, "brand3": raw}
    receipt = tmp_path / "triad_saved_receipt.json"
    expected = {
        "brand1": ("BRAND1_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED", 198, 139, 59),
        "brand2": ("BRAND2_PROCESSED_ONLY_SAVED_BYTES_REATTESTED", 49, 37, 12),
        "brand3": ("BRAND3_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED", 100, 68, 32),
    }
    for name, fn in [("brand1", mod.brand1), ("brand2", mod.brand2),
                     ("brand3", mod.brand3)]:
        status, count, train, cal = expected[name]
        result = {
            "status": status, "source_development_evs": count,
            "original_development_evs": count,
            "training_evs": train, "normal_only_calibration_evs": cal,
            "calibration_evs": cal, "model_sha256": "a" * 64,
            "full_three_profile_fit": False,
            "original_" + name + "_archive_sha256": "b" * 64,
        }
        monkeypatch.setattr(
            fn, "inspect_receipt",
            lambda *a, data=result, **kw: dict(data))
    return outputs, sources, receipt


def test_three_verified_development_models_save_and_reverify_no_unpickle(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    original = mod.attestation(outputs, sources, receipt)
    assert original["status"] == mod.STATUS
    assert original["three_partial_models_byte_reverified"] is True
    assert original["independent_physical_ev_fault_validation"] is False
    saved = mod.json_receipt(receipt)
    assert saved["development_vehicles_total"] == 347
    assert saved["verified_source_profile_count"] == 3
    assert saved["canonical_three_archive_fit_executed"] is False
    assert saved["raw_brand2_archive_claimed"] is False
    assert set(saved["profiles"]) == {"brand1", "brand2", "brand3"}
    assert saved["profiles"]["brand2"]["original_raw_archive_required"] is False
    assert saved["profiles"]["brand1"]["original_raw_archive_required"] is True
    assert saved["profiles"]["brand3"]["normal_calibration_vehicles"] == 32
    original_bytes = receipt.read_bytes()
    checked = mod.attestation(outputs, sources, receipt, verify_only=True)
    assert checked["models_loaded_or_unpickled"] is False
    assert receipt.read_bytes() == original_bytes
    with pytest.raises(mod.TrioEvidenceError, match="overwrite"):
        mod.attestation(outputs, sources, receipt)


def test_incomplete_original_profile_never_emits_acceptance_receipt(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(mod.brand3, "inspect_receipt", lambda *a, **k: {
        "status": "BLOCKED"})
    with pytest.raises(mod.TrioEvidenceError, match="partial candidate"):
        mod.attestation(outputs, sources, receipt)
    assert not receipt.exists()


def test_replay_receipt_rejects_changed_source_partial_manifest(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    mod.attestation(outputs, sources, receipt)
    p = outputs["brand2"] / "manifest.json"
    p.write_text(p.read_text() + "\n", encoding="utf-8")
    with pytest.raises(mod.TrioEvidenceError, match="does not match"):
        mod.attestation(outputs, sources, receipt, verify_only=True)


def test_separate_model_directories_shared_originals_allowed(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    assert mod.collect(outputs, sources)["verified_source_profile_count"] == 3
    outputs["brand2"] = outputs["brand1"]
    with pytest.raises(mod.TrioEvidenceError, match="separate"):
        mod.attestation(outputs, sources, receipt)
    assert not receipt.exists()


def test_original_folder_cannot_contain_model_result(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    sources["brand1"] = tmp_path
    # Exercise the source/model overlap guard directly: attestation would
    # reject the receipt's location first because it too is under tmp_path.
    with pytest.raises(mod.TrioEvidenceError, match="separate"):
        mod.collect(outputs, sources)
    with pytest.raises(mod.TrioEvidenceError, match="trio receipt cannot"):
        mod.attestation(outputs, sources, receipt)
    assert not receipt.exists()


@pytest.mark.parametrize("content", [
    '{"status":"FAILED","status":"PASSED"}',
    '{"nested":{"x":1,"x":2}}',
    '{"value":NaN}', '{"value":Infinity}', '{"value":-Infinity}',
])
def test_ambiguous_saved_trio_receipt_rejected(tmp_path, content):
    p = tmp_path / "receipt.json"
    p.write_text(content, encoding="utf-8")
    with pytest.raises(mod.TrioEvidenceError, match="ambiguous"):
        mod.json_receipt(p)


def test_malicious_scientific_pass_claim_rejected(tmp_path, monkeypatch):
    outputs, sources, receipt = fixture(tmp_path, monkeypatch)
    changed = outputs["brand1"] / "manifest.json"
    changed.write_text(json.dumps({
        "independent_physical_ev_fault_validation": True,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }), encoding="utf-8")
    with pytest.raises(mod.TrioEvidenceError, match="unsupported scientific"):
        mod.attestation(outputs, sources, receipt)
    assert not receipt.exists()
