"""Adversarial source-only tests for the saved G5/G6 receipt checker.

The fake comparator in these unit tests exercises the acceptance gate, not
the expensive canonical source-stream SHA-256 comparison or frozen models.
"""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_g5_saved_receipt.py"
spec = importlib.util.spec_from_file_location("verify_g5_saved_receipt", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

VALID_PROOF = {
    "status": "matched",
    "source_separated": True,
    "same_physical_ev": False,
    "g5_full_acceptance": False,
    "g6_independent_ev_acceptance": False,
    "compared_components": sorted(module.RUNTIME_FILES),
    "provenance_mismatches": [],
    "stream_mismatches": [],
    "record_count_mismatches": [],
}


def saved_root(tmp_path, changes=None):
    path = tmp_path / "replays"
    path.mkdir()
    receipt = dict(module.REQUIRED_RECEIPT)
    receipt.update(changes or {})
    (path / "two_run_summary.json").write_text(
        json.dumps(receipt), encoding="utf-8")
    for index in (1, 2):
        run_dir = path / f"original_run_{index}"
        (run_dir / "component_run").mkdir(parents=True)
        (run_dir / "runtime_report").mkdir()
    return path


def test_frozen_saved_receipt_passes_scoped_reverification_without_writes(tmp_path):
    root = saved_root(tmp_path)
    original = (root / "two_run_summary.json").read_bytes()
    called = []

    def fake_compare(left, right):
        called.append((left, right))
        return dict(VALID_PROOF)

    status = module.inspect_saved(root, comparator=fake_compare)
    assert status["status"] == "verified_scoped_engineering_reproducibility"
    assert status["runs_reverified"] == 2
    assert status["separate_original_sources"] == 5
    assert status["g5_full_acceptance"] is False
    assert status["g6_independent_ev_acceptance"] is False
    assert status["independent_physical_ev_fault_validation"] is False
    assert called == [(root / "original_run_1", root / "original_run_2")]
    assert (root / "two_run_summary.json").read_bytes() == original
    assert sorted(p.name for p in root.iterdir()) == [
        "original_run_1", "original_run_2", "two_run_summary.json"]


@pytest.mark.parametrize("change", [
    {"schema_version": "unknown"},
    {"status": "failed"},
    {"stage": "original_five_archive_execution_or_inventory"},
    {"scope": "universal_vehicle"},
    {"runs_completed": 1},
    {"runs_completed": True},  # bool must not pass as int 2
    {"do_not_consume": True},
    {"source_separated": False},
    {"scoped_g6_reproducibility": False},
    {"g5_full_acceptance": True},
    {"g6_independent_ev_acceptance": True},
    {"independent_physical_ev_fault_validation": True},
])
def test_tampered_or_overclaimed_receipt_is_rejected_before_comparison(tmp_path, change):
    root = saved_root(tmp_path, change)
    with pytest.raises(module.ComparisonError, match="unverified receipt"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


@pytest.mark.parametrize("field", [
    "status", "stage", "scope", "source_separated",
    "independent_physical_ev_fault_validation",
])
def test_missing_required_receipt_field_fails(tmp_path, field):
    root = saved_root(tmp_path)
    data = json.loads((root / "two_run_summary.json").read_text())
    del data[field]
    (root / "two_run_summary.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(module.ComparisonError, match="unverified receipt"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


@pytest.mark.parametrize("marker", ["failed_run", "error_type", "error"])
def test_failed_run_markers_fail_even_if_status_says_matched(tmp_path, marker):
    root = saved_root(tmp_path, {marker: 1})
    with pytest.raises(module.ComparisonError, match="failed-run markers"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


@pytest.mark.parametrize("change", [
    {"status": "different"},
    {"stream_mismatches": ["charging"]},
    {"record_count_mismatches": ["motor"]},
    {"provenance_mismatches": ["code_sha256"]},
    {"same_physical_ev": True},
    {"source_separated": False},
    {"g5_full_acceptance": True},
    {"compared_components": ["battery"]},
    {"g6_independent_ev_acceptance": True},
])
def test_failed_canonical_recomparison_never_certifies_saved_output(tmp_path, change):
    root = saved_root(tmp_path)
    proof = dict(VALID_PROOF)
    proof.update(change)
    with pytest.raises(module.ComparisonError, match="did not reattest"):
        module.inspect_saved(root, comparator=lambda *_: proof)


def test_missing_or_unparseable_saved_receipt_is_rejected(tmp_path):
    root = tmp_path / "missing"
    root.mkdir()
    with pytest.raises(module.ComparisonError):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))
    (root / "two_run_summary.json").write_text("INVALID JSON", encoding="utf-8")
    with pytest.raises(module.ComparisonError):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


def test_cli_failure_redacts_paths_and_does_not_run_models(tmp_path, capsys):
    missing = tmp_path / "private-source-dir"
    code = module.main(["--output-root", str(missing)])
    out = capsys.readouterr().out
    assert code == 1
    result = json.loads(out)
    assert result["status"] == "failed"
    assert result["do_not_consume"] is True
    assert str(missing) not in out
    assert "saved_evidence_not_verified" in out


@pytest.mark.parametrize("dirname", [
    "original_run_1",
    "original_run_1/component_run",
    "original_run_2/runtime_report",
])
def test_missing_nested_evidence_directory_fails_before_comparison(tmp_path, dirname):
    root = saved_root(tmp_path)
    target = root / dirname
    if dirname.count("/") == 0:
        (target / "component_run").rmdir()
        (target / "runtime_report").rmdir()
    target.rmdir()
    with pytest.raises(module.ComparisonError, match="unsafe saved evidence"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


@pytest.mark.parametrize("dirname", [
    "original_run_1/component_run",
    "original_run_2/runtime_report",
])
def test_symlinked_nested_evidence_directory_is_rejected(tmp_path, dirname):
    root = saved_root(tmp_path)
    target = root / dirname
    alternate = root / "original_run_1" / "runtime_report"
    if target == alternate:
        alternate = root / "original_run_2" / "component_run"
    target.rmdir()
    try:
        target.symlink_to(alternate, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("platform does not allow creating directory symlinks")
    with pytest.raises(module.ComparisonError, match="unsafe saved evidence"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


def test_duplicate_top_level_receipt_key_rejected(tmp_path):
    root = saved_root(tmp_path)
    receipt = root / "two_run_summary.json"
    original = receipt.read_text(encoding="utf-8")
    assert original.endswith("}")
    # A permissive JSON parser would silently accept the last status value.
    receipt.write_text(original[:-1] + ', "status": "matched"}', encoding="utf-8")
    with pytest.raises(module.ComparisonError, match="JSON|duplicate"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


def test_duplicate_nested_research_json_key_rejected(tmp_path):
    root = saved_root(tmp_path)
    receipt = root / "two_run_summary.json"
    original = receipt.read_text(encoding="utf-8")
    assert original.endswith("}")
    receipt.write_text(original[:-1] +
        ', "research_note": {"status": "failed", "status": "matched"}}',
        encoding="utf-8")
    with pytest.raises(module.ComparisonError, match="JSON|duplicate"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


def test_duplicate_key_guard_accepts_distinct_keys():
    assert module.read_json_file is not None
    from healthcar.g5_reproducibility import reject_duplicate_json_keys
    assert reject_duplicate_json_keys([("a", 1), ("b", 2)]) == {"a": 1, "b": 2}
    with pytest.raises(module.ComparisonError, match="duplicate"):
        reject_duplicate_json_keys([("a", 1), ("a", 2)])


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_nonfinite_json_receipts_rejected(tmp_path, token):
    root = saved_root(tmp_path)
    receipt = root / "two_run_summary.json"
    original = receipt.read_text(encoding="utf-8")
    assert original.endswith("}")
    receipt.write_text(original[:-1] + ', "injected_number": ' + token + '}',
                       encoding="utf-8")
    with pytest.raises(module.ComparisonError, match="invalid JSON|nonfinite"):
        module.inspect_saved(root, comparator=lambda *_: pytest.fail("must not compare"))


@pytest.mark.parametrize("source", [
    '{"status": "failed", "status": "passed"}',
    '{"status": "passed", "test_value": NaN}',
    '{"status": "passed", "test_value": Infinity}',
    '{"status": "passed", "test_value": {"x": 1, "x": 2}}',
])
def test_embedded_original_runner_json_rejects_ambiguous_values(
        tmp_path, monkeypatch, source):
    """The original 12-stage runner summary must be strict even though its
    separate legacy semantic verifier uses default Python json.loads.
    """
    import healthcar.g5_reproducibility as g5
    run = tmp_path / "original_run_1"
    (run / "component_run").mkdir(parents=True)
    (run / "runtime_report").mkdir()
    (run / "summary.json").write_text(json.dumps({
        "schema_version": g5.SCENARIO_SCHEMA,
        "status": "passed",
        "stage": "complete_source_separated_offline_verification",
        "pinned_original_component_verifiers_completed": True,
        "post_run_inventory_completed": True,
        "fully_integrated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }), encoding="utf-8")
    (run / "component_run" / "summary.json").write_text(
        source, encoding="utf-8")
    def must_not_validate(*args, **kwargs):
        pytest.fail("ambiguous original runner JSON reached semantic validator")
    monkeypatch.setattr(g5, "validate_runner_summary", must_not_validate)
    with pytest.raises(g5.ComparisonError, match="invalid JSON report"):
        g5.evidence(run)


def test_embedded_original_runner_good_json_reaches_canonical_validator(
        tmp_path, monkeypatch):
    """Control confirms the strict guard itself does not veto valid JSON."""
    import healthcar.g5_reproducibility as g5
    run = tmp_path / "original_run_1"
    (run / "component_run").mkdir(parents=True)
    (run / "runtime_report").mkdir()
    (run / "summary.json").write_text(json.dumps({
        "schema_version": g5.SCENARIO_SCHEMA,
        "status": "passed",
        "stage": "complete_source_separated_offline_verification",
        "pinned_original_component_verifiers_completed": True,
        "post_run_inventory_completed": True,
        "fully_integrated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }), encoding="utf-8")
    (run / "component_run" / "summary.json").write_text(
        '{"status":"passed"}', encoding="utf-8")
    class CanonicalCalled(Exception):
        pass
    def checkpoint(*args, **kwargs):
        raise CanonicalCalled()
    monkeypatch.setattr(g5, "validate_runner_summary", checkpoint)
    with pytest.raises(CanonicalCalled):
        g5.evidence(run)


def test_original_five_archive_digest_pins_resist_registry_substitution():
    """Self-consistent rewritten registry and old runner receipts must fail."""
    import healthcar.g5_reproducibility as g5
    originals = dict(g5.INDEPENDENT_FIVE_ARCHIVE_SHA256)
    assert len(originals) == 5
    assert g5.require_independent_source_archive_pins(originals) is None
    for source in originals:
        forged = dict(originals)
        forged[source] = "0" * 64
        with pytest.raises(g5.ComparisonError, match="independent frozen"):
            g5.require_independent_source_archive_pins(forged)
    with pytest.raises(g5.ComparisonError, match="independent frozen"):
        g5.require_independent_source_archive_pins(
            {k: v for k, v in originals.items() if k != "battery"})
    with pytest.raises(g5.ComparisonError, match="independent frozen"):
        g5.require_independent_source_archive_pins(None)
