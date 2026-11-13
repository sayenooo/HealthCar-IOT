"""Synthetic runner wrappers around unmodified original source-event fixtures.

These tests do NOT claim a new execution of third-party frozen models. They
exercise the post-run audit boundary with the already recorded real-event
examples. Modified/malicious records are only test fixtures.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from healthcar.component_results import adapt_result
sys.path.insert(0, str(ROOT / "scripts"))
from run_component_checks import bind_runtime_result_streams
from healthcar.runtime_inventory import (
    RUNTIME_FILES, REQUIRED_STEPS, run, InventoryError,
)

RAW_FIXTURES = [
    r["event"] for r in json.loads(
        (ROOT / "tests/fixtures/component_events.json").read_text(encoding="utf8")
    )["records"]
]


def build_synthetic_runner(tmp_path):
    work = tmp_path / "synthetic_runner"
    work.mkdir()
    summary = {
        "status": "passed", "fully_integrated": False,
        "ev_component_acceptance_changed": False,
        "packages": {
            component: {"file": f"synthetic_{component}.zip", "sha256": "a"*64}
            for component in RUNTIME_FILES
        },
        "steps": [
            {"name": name, "status": "passed", "exit_code": 0}
            for name in REQUIRED_STEPS
        ],
    }
    (work / "summary.json").write_text(json.dumps(summary))
    for component, filename in RUNTIME_FILES.items():
        records = [
            adapt_result(deepcopy(event))
            for event in RAW_FIXTURES
            if event["component"] == component
        ]
        assert records
        (work / filename).write_text(
            "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in records),
            encoding="utf8",
        )
    return work


def test_real_fixture_examples_from_all_five_components_read_without_new_inference(tmp_path):
    work = build_synthetic_runner(tmp_path)
    a = run(work, tmp_path / "a")
    b = run(work, tmp_path / "b")
    assert a == b
    assert a["status"] == "passed"
    assert a["mode"] == "post_run_runtime_output_inventory_not_new_inference"
    assert a["total_records"] == 15
    assert a["total_unavailable"] == 4
    assert a["components_present"] == sorted(RUNTIME_FILES)
    assert a["fully_integrated"] is False
    assert a["battery_external_ev_validation"] is False
    assert a["physical_failure_probability_produced"] is False
    assert a["total_notifications"] == 0
    assert len(a["files"]) == 5
    assert all(len(f["sha256_as_consumed"]) == 64 for f in a["files"])
    assert "NASA" not in json.dumps(a["representative_research_only_statuses"])
    assert "fully_integrated" in (tmp_path/"a"/"summary.json").read_text()
    report = (tmp_path/"a"/"report.md").read_text()
    assert all(f"## {c.title()}" in report for c in RUNTIME_FILES)
    assert "Saved" not in report or "not" in report.lower()
    assert "G5 unified" in report
    assert not (tmp_path/"a"/"events.jsonl").exists()
    with pytest.raises(FileExistsError):
        run(work, tmp_path / "a")


@pytest.mark.parametrize("failure", [
    "runner_failed", "step_missing", "step_failed", "bad_packages", "missing_file",
    "invalid_json", "wrong_component", "source_scope_tampered", "made_up_physical_risk",
    "duplicate_source_clock", "nonmonotonic_source_clock", "invalid_prediction",
    "unknown_schema", "empty_file"
])
def test_fail_closed_on_source_or_runner_violation(tmp_path, failure):
    work = build_synthetic_runner(tmp_path)
    source = work / RUNTIME_FILES["battery"]
    records = [json.loads(x) for x in source.read_text().splitlines()]
    if failure in {"runner_failed", "step_missing", "step_failed", "bad_packages"}:
        path = work / "summary.json"
        summary = json.loads(path.read_text())
        if failure == "runner_failed":
            summary["status"] = "failed"
        elif failure == "step_missing":
            summary["steps"].pop()
        elif failure == "step_failed":
            summary["steps"][0]["status"] = "failed"
        else:
            summary["packages"].pop("battery")
        path.write_text(json.dumps(summary))
    elif failure == "missing_file":
        source.unlink()
    elif failure == "empty_file":
        source.write_text("")
    elif failure == "invalid_json":
        source.write_text("{{not-json}}\n")
    else:
        if failure == "wrong_component":
            records[0]["identity"]["component"] = "motor"
        elif failure == "source_scope_tampered":
            records[0]["scope"]["fully_integrated"] = True
        elif failure == "made_up_physical_risk":
            records[0]["physical_failure_probability"] = 0.95
        elif failure == "duplicate_source_clock":
            records.append(deepcopy(records[1]))
        elif failure == "nonmonotonic_source_clock":
            records[1]["timing"]["as_of"] = 5
        elif failure == "invalid_prediction":
            records[0]["prediction"]["value"] = 0.
        else:
            records[0]["schema_version"] = "untrusted.version"
        source.write_text("".join(json.dumps(x)+"\n" for x in records))
    if failure in {"runner_failed", "step_missing", "step_failed",
                   "bad_packages", "missing_file", "empty_file"}:
        with pytest.raises(InventoryError):
            run(work, tmp_path/"out")
        assert not (tmp_path/"out").exists()
    else:
        result = run(work, tmp_path/"out")
        assert result["status"] == "failed"
        assert result["do_not_consume"] is True
        assert "error" in result
        assert not (tmp_path/"out"/"report.md").exists()


def test_source_clock_isolated_between_independent_assets(tmp_path):
    work = build_synthetic_runner(tmp_path)
    battery = work / RUNTIME_FILES["battery"]
    records = [json.loads(x) for x in battery.read_text().splitlines()]
    # Recorded NASA cycle (6) is not compared to BMW elapsed time (10,20).
    assert records[-1]["identity"]["asset_type"] == "laboratory_cell"
    result = run(work, tmp_path/"out")
    assert result["status"] == "passed"
    groups = result["source_task_groups"]
    assert any(g["component"] == "battery" and
               g["asset_type"] == "laboratory_cell" for g in groups)
    assert any(g["component"] == "battery" and
               g["asset_type"] == "road_ev" for g in groups)
    assert result["battery_external_ev_validation"] is False


def test_existing_runner_artifacts_are_never_mutated(tmp_path):
    work = build_synthetic_runner(tmp_path)
    before = {p.name: p.read_bytes() for p in work.iterdir()}
    run(work, tmp_path/"out")
    assert before == {p.name: p.read_bytes() for p in work.iterdir()}


def test_reject_output_inside_input_and_unsafe_reuse(tmp_path):
    work = build_synthetic_runner(tmp_path)
    with pytest.raises(InventoryError, match="inside"):
        run(work, work / "report")
    assert not (work / "report").exists()
    with pytest.raises(InventoryError):
        run(work, tmp_path)


def test_cli_report_and_second_run_rejected(tmp_path):
    work = build_synthetic_runner(tmp_path)
    cmd = [
        sys.executable, str(ROOT / "scripts/report_verified_runtime_outputs.py"),
        "--work-dir", str(work), "--output-dir", str(tmp_path/"report")
    ]
    assert subprocess.run(cmd, capture_output=True).returncode == 0
    assert subprocess.run(cmd, capture_output=True).returncode == 1


def test_synthetic_positive_notification_is_preserved_not_recalibrated(tmp_path):
    work = build_synthetic_runner(tmp_path)
    source = work / RUNTIME_FILES["battery"]
    records = [json.loads(x) for x in source.read_text().splitlines()]
    assert records[1]["status"] == "available"
    records[1]["decision"]["review"] = True
    records[1]["decision"]["notification"] = True
    source.write_text("".join(json.dumps(x)+"\n" for x in records))
    result = run(work, tmp_path/"out")
    assert result["status"] == "passed"
    assert result["total_notifications"] == 1
    example = next(x for x in result["representative_research_only_statuses"]
                   if x["notification"])
    assert example["physical_failure_probability"] is None
    assert example["review"] is True
    assert result["battery_external_ev_validation"] is False


def test_explicit_unknown_issue_time_remains_unknown_not_invented(tmp_path):
    work = build_synthetic_runner(tmp_path)
    source = work / RUNTIME_FILES["battery"]
    rows = [json.loads(x) for x in source.read_text().splitlines()]
    assert rows[1]["status"] == "available"
    rows[1]["timing"]["forecast_issued_at"] = None
    source.write_text("".join(json.dumps(r)+"\n" for r in rows))
    result = run(work, tmp_path/"out")
    assert result["status"] == "passed"
    assert result["physical_failure_probability_produced"] is False


def pin_synthetic_original_runtime_files(work):
    """A synthetic success manifest with the same byte attestation as new runner."""
    summary_path = work / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["runtime_stream_binding_version"] = 1
    summary["runtime_streams"] = bind_runtime_result_streams(work)
    summary_path.write_text(json.dumps(summary))


def test_original_runner_stream_binding_passes_strict_inventory(tmp_path):
    work = build_synthetic_runner(tmp_path)
    pin_synthetic_original_runtime_files(work)
    report = run(work, tmp_path/"out", require_stream_binding=True)
    assert report["status"] == "passed"
    assert report["runtime_streams_bound_to_original_runner"] is True
    assert report["total_records"] == 15


@pytest.mark.parametrize("tamper", ["silent_delete", "silent_replace", "reorder", "append"])
def test_post_runner_byte_edits_always_fail_original_stream_binding(tmp_path, tamper):
    work = build_synthetic_runner(tmp_path)
    pin_synthetic_original_runtime_files(work)
    file = work / RUNTIME_FILES["motor"]
    rows = file.read_text().splitlines(keepends=True)
    assert len(rows) > 1
    if tamper == "silent_delete":
        file.write_text("".join(rows[:-1]))
    elif tamper == "silent_replace":
        records = [json.loads(row) for row in rows]
        records[0]["identity"]["source_id"] = "valid_but_modified_source"
        file.write_text("".join(json.dumps(r)+"\n" for r in records))
    elif tamper == "reorder":
        file.write_text("".join(reversed(rows)))
    else:
        file.write_text("".join(rows + [rows[-1]]))
    report = run(work, tmp_path/"out", require_stream_binding=True)
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True
    assert "error" in report
    assert not (tmp_path/"out"/"report.md").exists()


def test_legacy_post_runner_summary_not_accepted_in_strict_scenario(tmp_path):
    work = build_synthetic_runner(tmp_path)
    with pytest.raises(InventoryError, match="did not bind"):
        run(work, tmp_path/"strict", require_stream_binding=True)
    assert not (tmp_path/"strict").exists()
    legacy = run(work, tmp_path/"legacy")
    assert legacy["status"] == "passed"
    assert legacy["runtime_streams_bound_to_original_runner"] is False
    assert "NO original output-stream binding" in legacy["integrity_limit"]


def test_original_runner_stream_fingerprint_rejects_incomplete_frame(tmp_path):
    work = build_synthetic_runner(tmp_path)
    file = work / RUNTIME_FILES["charging"]
    file.write_bytes(file.read_bytes().rstrip(b"\n"))
    with pytest.raises(ValueError, match="Unframed|unframed"):
        bind_runtime_result_streams(work)
