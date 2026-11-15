"""Brand2 processed-only fit guardrails. Never confuse with external EV test."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fit_battery_v11_brand2_processed_only.py"
spec = importlib.util.spec_from_file_location("brand2_replay", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_canonical_source_plan_is_specific_and_not_fresh_test():
    spec, selection, frame, fit, cal = mod.canonical_plan()
    assert selection["method"] == "old__et"
    assert len(frame) == 49
    assert len(fit) == 37 and len(cal) == 12
    assert int((fit.label == 1).sum()) == 16
    assert int((cal.label == 1).sum()) == 0
    assert mod.sorted_ids_digest(cal.car) == mod.CALIBRATION_SHA256
    assert spec["protocol"]["seed"] == 20261114


def test_no_write_plan_only(capsys):
    assert mod.main(["--plan-only"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "BRAND2_PROCESSED_ONLY_PLAN_NOT_A_MODEL"
    assert report["method"] == "old__et"
    assert report["external_fault_validation"] is False


def test_refuse_existing_target_before_model_fit(tmp_path):
    target = tmp_path / "previous_result"
    target.mkdir()
    sentinel = target / "preserve.txt"
    sentinel.write_text("must remain intact", encoding="utf-8")
    with pytest.raises(mod.FinalFitError, match="existing"):
        mod.build(target)
    assert sentinel.read_text(encoding="utf-8") == "must remain intact"


def test_no_manifest_and_no_artifact_cannot_reverify(tmp_path):
    path = tmp_path / "unfitted"
    path.mkdir()
    with pytest.raises(mod.FinalFitError, match="manifest"):
        mod.inspect_receipt(path)


def test_false_three_profile_pass_rejected_before_any_model_load(tmp_path):
    path = tmp_path / "forged"
    path.mkdir()
    (path / "manifest.json").write_text(json.dumps({
        "schema_version": mod.SCHEMA,
        "status": mod.STATUS,
        "full_three_profile_fit": True,
        "original_raw_archives_verified": False,
        "independent_physical_ev_fault_validation": False,
        "external_evs_scored": 0,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "production_enabled": False,
    }), encoding="utf-8")
    with pytest.raises(mod.FinalFitError, match="inflated"):
        mod.inspect_receipt(path)


def test_processed_only_true_original_brand2_fit_and_tamper_rejection(tmp_path):
    """Real frozen CSV -> original 300-tree estimator -> score replay.

    Uses original 49 frozen development EVs, no tarball or external labels.
    It is a software reproducibility test, NOT independent EV validation.
    """
    dest = tmp_path / "brand2_original_frozen"
    result = mod.build(dest)
    assert result["status"] == "BRAND2_PROCESSED_ONLY_SAVED_BYTES_REATTESTED"
    assert result["original_development_evs"] == 49
    assert result["calibration_evs"] == 12
    assert result["full_three_profile_fit"] is False
    assert result["independent_ev_validation"] is False
    receipt = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    assert receipt["smoke"]["known_development_calibration_scores_recomputed"] == 12
    assert receipt["external_evs_scored"] == 0
    assert mod.inspect_receipt(dest)["status"] == result["status"]
    binary = dest / "brand2_development_candidate.joblib"
    with binary.open("ab") as f:
        f.write(b"tamper")
    with pytest.raises(mod.FinalFitError, match="tampered"):
        mod.inspect_receipt(dest)
    assert (dest / "manifest.json").is_file()


def test_published_original_sha_pins_reject_rehashed_mutation(monkeypatch):
    """Rehashing a modified local CSV + local freeze never substitutes
    for the independently pinned original v11 published source bytes.
    """
    original = mod.sha256_file
    def corrupt_local_source(path):
        if Path(path).name == "brand2_vehicle_features.csv":
            return "0" * 64
        return original(path)
    monkeypatch.setattr(mod, "sha256_file", corrupt_local_source)
    with pytest.raises(mod.FinalFitError, match="published original v11"):
        mod.canonical_plan()


def test_published_inner_choice_sha_is_immutable_even_with_self_consistent_repo():
    plan = mod.preflight()
    fake = dict(plan, selection_sha256="0" * 64)
    with pytest.raises(mod.FinalFitError, match="published original v11"):
        mod.require_published_originals(fake)


def test_original_freeze_git_blob_is_pinned_without_writing(monkeypatch):
    plan = mod.preflight()
    assert mod.original_git_blob_sha1(
        mod.BATTERY / "protocols" / "feature_augmentation_v11_freeze.json"
    ) == mod.ORIGINAL_FREEZE_GIT_BLOB_SHA1
    monkeypatch.setattr(mod, "original_git_blob_sha1", lambda path: "0" * 40)
    with pytest.raises(mod.FinalFitError, match="published original v11"):
        mod.require_published_originals(plan)


@pytest.mark.parametrize("tampered", [
    '{"status":"BLOCKED","status":"BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION"}',
    '{"status":"BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION","nested":{"a":1,"a":2}}',
    '{"status":"BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION","value":NaN}',
    '{"status":"BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION","value":Infinity}',
    '{"status":"BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION","value":-Infinity}',
])
def test_ambiguous_saved_brand2_receipt_rejected_before_model_load(tmp_path, monkeypatch, tampered):
    root = tmp_path / "tampered_partial_receipt"
    root.mkdir()
    (root / "manifest.json").write_text(tampered, encoding="utf-8")
    monkeypatch.setattr(mod.joblib, "load", lambda *a, **kw: pytest.fail("model load forbidden"))
    with pytest.raises(mod.FinalFitError, match="duplicate|nonfinite"):
        mod.inspect_receipt(root)
