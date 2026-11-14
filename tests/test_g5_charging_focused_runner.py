"""Source-only focused Charging orchestration: fail-closed and no full G5 claims."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/run_g5_charging_focused.py"
spec = importlib.util.spec_from_file_location("run_g5_charging_focused", SCRIPT)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

ANCHOR = "results/session_risk/healthcar_session_risk_results.jsonl"


def fixture(tmp_path, monkeypatch, outcomes=("passed", "passed"), mutate=False, attest=True):
    fake_repo = tmp_path / "repository"
    (fake_repo / "components/charging/reference").mkdir(parents=True)
    original_zip_dir = tmp_path / "originals"
    original_zip_dir.mkdir()
    archive = original_zip_dir / "charging.zip"
    archive.write_bytes(b"original test ZIP sentinel")
    pinned_bytes = b'{"estimate":0.4,"fault_probability":0.4}\n'
    pkg_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    reference_hash = hashlib.sha256(pinned_bytes).hexdigest()
    packages = {name: {"sha256": pkg_hash, "archive_root": "HealthCar_Charging"}
                for name in ("battery", "motor", "inverter", "thermal", "charging")}
    (fake_repo / "components/research_packages.json").write_text(
        json.dumps({"packages": packages}))
    (fake_repo / "components/charging/reference/runtime_sources.json").write_text(
        json.dumps({"files_sha256": {ANCHOR: reference_hash}}))
    monkeypatch.setattr(runner, "ROOT", fake_repo)
    monkeypatch.setattr(
        runner, "resolve_archives",
        lambda sources, registry: {name: archive for name in registry})
    work_package = tmp_path / "focused" / "packages/HealthCar_Charging"

    def extract(_archive, destination, root):
        (work_package / ANCHOR).parent.mkdir(parents=True)
        (work_package / ANCHOR).write_bytes(pinned_bytes)
        return work_package

    monkeypatch.setattr(runner, "extract_package", extract)
    monkeypatch.setattr(runner, "overlay_code", lambda *a: {"dummy_code": "hash"})
    states = list(outcomes)
    calls = []

    def stage(name, script, args, cwd, logs, timeout):
        calls.append(name)
        status = states.pop(0)
        if name == "charging_session_risk" and status == "passed" and attest:
            path = work_package / "results/session_risk/verification_summary.json"
            path.write_text(json.dumps({
                "test_model_replay_rows": 1,
                "frozen_reference_gate": {
                    "reference_untouched": True, "strict_nonprobability_fields": True,
                    "reference_sha256": reference_hash,
                    "numeric_abs_tolerance": 1e-12,
                    "reference_rows": 1, "max_numeric_abs_difference": 1e-16
                }}))
        if mutate:
            (work_package / ANCHOR).write_bytes(b"changed!")
        return {"name": name, "status": status, "exit_code": 0}

    monkeypatch.setattr(runner, "run_step", stage)
    output = tmp_path / "focused"
    return original_zip_dir, output, calls


def test_focused_two_step_pass_still_not_g5(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch)
    result = runner.focused_replay(source, output)
    assert calls == ["charging_session_risk", "charging_runtime"]
    assert result["status"] == "passed"
    assert not result["g5_full_acceptance"]
    assert not result["g6_reproducibility"]
    assert result["do_not_consume"] is True
    assert result["original_reference_immutable"]
    assert (output / "summary.json").is_file()


def test_charging_risk_failure_blocks_next_step(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch, outcomes=("failed",))
    report = runner.focused_replay(source, output)
    assert report["status"] == "failed"
    assert report["failed_step"] == "charging_session_risk"
    assert calls == ["charging_session_risk"]


def test_charging_runtime_failure_not_accepted(tmp_path, monkeypatch):
    source, output, calls = fixture(
        tmp_path, monkeypatch, outcomes=("passed", "failed"))
    report = runner.focused_replay(source, output)
    assert report["status"] == "failed"
    assert report["failed_step"] == "charging_runtime"
    assert calls == ["charging_session_risk", "charging_runtime"]


def test_runtime_ref_mutation_is_not_accepted(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch, mutate=True)
    report = runner.focused_replay(source, output)
    assert report["status"] == "failed"
    assert report["error_type"] == "ValueError"
    assert report["failed_step"] == "frozen_reference_integrity"
    assert calls == ["charging_session_risk"]


def test_existing_output_root_never_overwritten(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch)
    output.mkdir(parents=True)
    sentinel = output / "keep.txt"
    sentinel.write_text("unchanged")
    with pytest.raises(ValueError, match="existing output"):
        runner.focused_replay(source, output)
    assert sentinel.read_text() == "unchanged"
    assert calls == []


def test_outside_repository_root_required(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="fresh output"):
        runner.focused_replay(source, source / "bad")
    assert calls == []


def test_old_verifier_without_new_reference_attestation_rejected(tmp_path, monkeypatch):
    source, output, calls = fixture(tmp_path, monkeypatch, attest=False)
    result = runner.focused_replay(source, output)
    assert result["status"] == "failed"
    assert result["error_type"] == "ValueError"
    assert calls == ["charging_session_risk"]
