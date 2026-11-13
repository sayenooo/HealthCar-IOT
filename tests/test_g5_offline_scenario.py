"""Tests for the one-command five-source scenario.

Heavy original ZIP/model work is NEVER faked as scientific evidence: here the
runner process is explicitly mocked. The production implementation invokes the
unmodified real runner and checks the five original package SHA-256 files.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import run_g5_offline_scenario as scenario
from run_component_checks import bind_runtime_result_streams, run_step
from healthcar.component_results import adapt_result
from healthcar.runtime_inventory import RUNTIME_FILES, REQUIRED_STEPS
from healthcar.g5_reproducibility import (
    compare as compare_g5_runs, ComparisonError, REPRODUCIBILITY_DISTRIBUTIONS
)
from compare_g5_runs import main as compare_g5_main

MANIFEST = ROOT / "examples" / "g5_offline" / "scenario.json"
EVENTS = [
    r["event"] for r in json.loads(
        (ROOT / "tests" / "fixtures" / "component_events.json").read_text()
    )["records"]
]


def source_folder(tmp_path):
    p = tmp_path / "original"
    p.mkdir()
    return p


def make_fake_original_runner(work, *, mutation=None, status="passed"):
    """Synthetic completed-runner wrapper using recorded source-event examples."""
    work.mkdir(parents=True)
    registry = json.loads(
        (ROOT / "components" / "research_packages.json").read_text()
    )["packages"]
    summary = {
        "status": status,
        "python": sys.version,
        "code_sha256": {"tests/synthetic_fixture.py": "b" * 64},
        "dependency_versions": {
            package: "0.0.0-synthetic"
            for package in (
                "numpy", "pandas", "scipy", "scikit-learn",
                "joblib", "pyarrow", "xlrd", "threadpoolctl",
            )
        },
        "fully_integrated": False,
        "ev_component_acceptance_changed": False,
        "packages": {
            name: {"file": item["file"], "sha256": item["sha256"]}
            for name, item in registry.items()
        },
        "steps": [
            {"name": k, "status": "passed", "exit_code": 0}
            for k in REQUIRED_STEPS
        ],
    }
    (work / "summary.json").write_text(json.dumps(summary))
    for component, filename in RUNTIME_FILES.items():
        normalized = [
            adapt_result(deepcopy(e)) for e in EVENTS
            if e["component"] == component
            and e["task"] not in scenario.NOT_EXECUTED_IN_OFFLINE_SCENARIO
        ]
        assert normalized
        (work / filename).write_text(
            "".join(json.dumps(r) + "\n" for r in normalized)
        )
    # Synthetically model the NEW original runner's own file attestation.
    # The PR's production runner computes this only after all 12 checks.
    summary["runtime_stream_binding_version"] = 1
    summary["runtime_streams"] = bind_runtime_result_streams(work)
    (work / "summary.json").write_text(json.dumps(summary))
    if mutation:
        mutation(work)


def patch_source_and_runner(monkeypatch, *, mutation=None, exit_code=0):
    observed_commands = []
    def pretend_archives(packages_dir, registry):
        assert set(registry) == set(RUNTIME_FILES)
        return {c: packages_dir / registry[c]["file"] for c in registry}
    def pretend_runner(cmd, *, cwd, stdout, stderr, timeout, check):
        observed_commands.append(cmd)
        assert cmd[0] == sys.executable
        assert cmd[1] == str(ROOT / "scripts" / "run_component_checks.py")
        assert "--packages-dir" in cmd
        assert "--work-dir" in cmd
        assert "--timeout" in cmd
        if exit_code == 0:
            wd = Path(cmd[cmd.index("--work-dir") + 1])
            make_fake_original_runner(wd, mutation=mutation)
        return SimpleNamespace(returncode=exit_code)
    monkeypatch.setattr(scenario, "resolve_archives", pretend_archives)
    monkeypatch.setattr(scenario.subprocess, "run", pretend_runner)
    return observed_commands


def test_manifest_is_exact_five_original_package_task_asset_and_clock_contract():
    registry = json.loads(
        (ROOT / "components" / "research_packages.json").read_text()
    )["packages"]
    m, sha = scenario.load_scenario(MANIFEST, registry)
    assert len(m["components"]) == 5
    assert len(sha) == 64
    assert {
        c["component"] for c in m["components"]
    } == {"battery", "motor", "inverter", "thermal", "charging"}
    assert {
        t for c in m["components"] for t in c["supported_tasks"]
    } == set(scenario.TASKS)
    assert all(c["source_package_sha256"] == registry[c["component"]]["sha256"]
               for c in m["components"])


@pytest.mark.parametrize("violation", [
    "source_digest", "extra_source", "component_missing",
    "duplicate_component", "unexpected_task", "asset_type",
    "clock_basis", "runtime_filename", "wrong_mode", "unknown_key",
])
def test_incompatible_scenario_rejected_before_outputs(tmp_path, violation):
    data = json.loads(MANIFEST.read_text())
    first = data["components"][0]
    if violation == "source_digest":
        first["source_package_sha256"] = "0" * 64
    elif violation == "extra_source":
        data["components"].append(deepcopy(first))
    elif violation == "component_missing":
        data["components"].pop()
    elif violation == "duplicate_component":
        data["components"][1] = deepcopy(first)
    elif violation == "unexpected_task":
        first["supported_tasks"].append("real_car_fatal_failure_probability")
    elif violation == "asset_type":
        first["physical_asset_types"] = ["road_ev"]
    elif violation == "clock_basis":
        first["time_bases"] = ["UTC"]
    elif violation == "runtime_filename":
        first["runtime_results_filename"] = "../outside.jsonl"
    elif violation == "wrong_mode":
        data["mode"] = "live_diagnosis"
    elif violation == "unknown_key":
        data["exec"] = "arbitrary command"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data))
    with pytest.raises(scenario.ScenarioError):
        scenario.run_scenario(path, source_folder(tmp_path), tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_bad_original_archive_hashes_never_create_a_run(tmp_path):
    source = source_folder(tmp_path)  # no original trusted ZIPs
    with pytest.raises(scenario.ScenarioError, match="not verified"):
        scenario.run_scenario(MANIFEST, source, tmp_path/"out")
    assert not (tmp_path / "out").exists()


def test_one_command_runs_existing_verifier_then_source_aware_report(monkeypatch,tmp_path):
    cmds = patch_source_and_runner(monkeypatch)
    out = tmp_path / "scenario_out"
    result = scenario.run_scenario(MANIFEST, source_folder(tmp_path), out)
    assert len(cmds) == 1
    assert result["status"] == "passed"
    assert result["stage"] == "complete_source_separated_offline_verification"
    assert result["pinned_original_component_verifiers_completed"] is True
    assert result["post_run_inventory_completed"] is True
    assert result["one_physical_ev_across_sources"] is False
    assert result["fully_integrated"] is False
    assert result["g5_full_acceptance"] is False
    assert result["g6_independent_ev_acceptance"] is False
    assert result["new_scientific_model_metrics"] is False
    assert result["execution_wall_seconds_excluding_archive_preflight"] >= 0
    assert result["execution_environment"]["python_version"]
    assert result["execution_environment"]["os"]
    assert result["execution_environment"]["architecture"] is not None
    assert set(result["runtime_result_record_counts"]) == set(RUNTIME_FILES)
    assert sum(result["runtime_result_record_counts"].values()) == 14
    assert result["tasks_not_executed_by_scenario"]["battery"] == ["lab_soh_forecast"]
    assert "lab_soh_forecast" not in result["observed_tasks_by_component"]["battery"]
    assert (out / "component_run" / "summary.json").is_file()
    assert (out / "runtime_report" / "summary.json").is_file()
    assert (out / "runtime_report" / "report.md").is_file()
    assert (out / "summary.json").is_file()
    assert json.loads((out / "summary.json").read_text())["status"] == "passed"
    with pytest.raises(scenario.ScenarioError,match="already exists"):
        scenario.run_scenario(MANIFEST, tmp_path / "original", out)


@pytest.mark.parametrize("failure",["runner_nonzero","runtime_tamper","missing_stream","runner_incomplete","runner_hash_mismatch","runner_summary_missing","runner_summary_corrupt","silent_valid_row_deleted","silent_valid_row_changed","unbound_legacy_output"])
def test_failed_runner_or_inventory_never_reports_success(monkeypatch,tmp_path,failure):
    def mutation(work):
        if failure == "runtime_tamper":
            p = work / RUNTIME_FILES["motor"]
            p.write_text('{"faked":"EV healthy"}\n')
        elif failure == "missing_stream":
            (work / RUNTIME_FILES["charging"]).unlink()
        elif failure == "silent_valid_row_deleted":
            p = work / RUNTIME_FILES["battery"]
            lines = p.read_text().splitlines(keepends=True)
            assert len(lines) >= 2
            p.write_text("".join(lines[1:]))
        elif failure == "silent_valid_row_changed":
            p = work / RUNTIME_FILES["battery"]
            lines = [json.loads(x) for x in p.read_text().splitlines()]
            lines[0]["identity"]["source_id"] = "synthetic_changed_but_still_valid"
            p.write_text("".join(json.dumps(x) + "\n" for x in lines))
        elif failure == "runner_summary_missing":
            (work / "summary.json").unlink()
        elif failure == "runner_summary_corrupt":
            (work / "summary.json").write_text('{"status":')
        elif failure == "unbound_legacy_output":
            p = work / "summary.json"
            x = json.loads(p.read_text())
            del x["runtime_streams"]
            del x["runtime_stream_binding_version"]
            p.write_text(json.dumps(x))
        elif failure in {"runner_incomplete", "runner_hash_mismatch"}:
            p = work / "summary.json"
            x = json.loads(p.read_text())
            if failure == "runner_incomplete":
                x["steps"][0]["status"] = "failed"
            else:
                x["packages"]["battery"]["sha256"] = "0"*64
            p.write_text(json.dumps(x))
    patch_source_and_runner(
        monkeypatch, mutation=mutation,
        exit_code=1 if failure=="runner_nonzero" else 0,
    )
    out = tmp_path / "out"
    result = scenario.run_scenario(MANIFEST, source_folder(tmp_path), out)
    assert result["status"] == "failed"
    assert result["do_not_consume"] is True
    assert result["g5_full_acceptance"] is False
    assert result["g6_independent_ev_acceptance"] is False
    assert "error" in result
    if failure in {"runner_summary_missing", "runner_summary_corrupt"}:
        assert result["stage"] == "runner_summary_validation"
    assert not (out / "runtime_report" / "report.md").exists()
    assert json.loads((out/"summary.json").read_text())["status"] == "failed"


def test_original_source_package_dir_is_not_a_write_target(tmp_path):
    folder = source_folder(tmp_path)
    with pytest.raises(scenario.ScenarioError, match="separate"):
        scenario.run_scenario(MANIFEST, folder, folder / "derived")
    assert not (folder / "derived").exists()


def test_timeout_is_validated_before_any_source_or_output(tmp_path):
    folder = source_folder(tmp_path)
    with pytest.raises(scenario.ScenarioError, match="timeout"):
        scenario.run_scenario(MANIFEST, folder, tmp_path/"run", step_timeout=0)
    assert not (tmp_path/"run").exists()
    with pytest.raises(scenario.ScenarioError, match="timeout"):
        scenario.run_scenario(MANIFEST, folder, tmp_path/"run", step_timeout=100000)



def test_overall_runner_timeout_fails_closed_and_retry_uses_fresh_directory(
    monkeypatch, tmp_path
):
    """A hung child must never report success; a fresh retry can recover."""
    source = source_folder(tmp_path)
    observed = []

    def fake_archives(packages_dir, registry):
        return {name: packages_dir / entry["file"]
                for name, entry in registry.items()}

    def timeout_runner(cmd, *, cwd, stdout, stderr, timeout, check):
        observed.append(("timeout", timeout))
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout)

    monkeypatch.setattr(scenario, "resolve_archives", fake_archives)
    monkeypatch.setattr(scenario.subprocess, "run", timeout_runner)
    failed_dir = tmp_path / "failed_attempt"
    failed = scenario.run_scenario(MANIFEST, source, failed_dir, step_timeout=1)

    assert observed == [("timeout", len(REQUIRED_STEPS) + 301)]
    assert failed["status"] == "failed"
    assert failed["stage"] == "component_timeout"
    assert failed["do_not_consume"] is True
    assert failed["pinned_original_component_verifiers_completed"] is False
    assert not (failed_dir / "runtime_report" / "report.md").exists()
    assert json.loads((failed_dir / "summary.json").read_text())["status"] == "failed"

    # Failed attempt is immutable by default; never recycle its directory.
    with pytest.raises(scenario.ScenarioError, match="already exists"):
        scenario.run_scenario(MANIFEST, source, failed_dir)

    # A new run directory allows recovery; fixture runner is NOT real inference.
    patch_source_and_runner(monkeypatch)
    recovered_dir = tmp_path / "recovered_attempt"
    recovered = scenario.run_scenario(MANIFEST, source, recovered_dir)
    assert recovered["status"] == "passed"
    assert recovered["post_run_inventory_completed"] is True
    assert recovered["g5_full_acceptance"] is False
    assert recovered["g6_independent_ev_acceptance"] is False
    assert json.loads((failed_dir / "summary.json").read_text())["status"] == "failed"


def test_runner_os_error_keeps_failure_summary_and_blocks_reuse(
    monkeypatch, tmp_path
):
    """Process launch errors are diagnostic, never treated as a completed run."""
    source = source_folder(tmp_path)

    def fake_archives(packages_dir, registry):
        return {name: packages_dir / entry["file"]
                for name, entry in registry.items()}

    def broken_runner(cmd, *, cwd, stdout, stderr, timeout, check):
        raise OSError("synthetic process start failure")

    monkeypatch.setattr(scenario, "resolve_archives", fake_archives)
    monkeypatch.setattr(scenario.subprocess, "run", broken_runner)
    out = tmp_path / "launch_error"
    result = scenario.run_scenario(MANIFEST, source, out)
    assert result["status"] == "failed"
    assert result["do_not_consume"] is True
    assert "synthetic process start failure" in result["error"]
    assert json.loads((out / "summary.json").read_text())["status"] == "failed"
    assert not (out / "runtime_report" / "report.md").exists()



def test_individual_verifier_process_launch_error_is_recorded_not_raised(
    monkeypatch, tmp_path
):
    """An OSError from the child launcher produces a failed, logged step."""
    def broken_run(*args, **kwargs):
        raise OSError("synthetic missing verifier executable")

    monkeypatch.setattr(subprocess, "run", broken_run)
    result = run_step(
        "motor", tmp_path / "absent_verifier.py", [], tmp_path, tmp_path, 3
    )
    assert result["name"] == "motor"
    assert result["status"] == "failed"
    assert result["exit_code"] is None
    assert result["wall_seconds"] >= 0
    assert result["command"][0] == sys.executable
    assert "Verifier launch error (OSError)" in (
        tmp_path / "motor.log"
    ).read_text()
    assert "synthetic missing verifier" in (tmp_path / "motor.log").read_text()


def test_individual_verifier_timeout_is_recorded_with_step_deadline(
    monkeypatch, tmp_path
):
    """An expired per-stage verifier cannot be counted as a successful step."""
    def hung_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", hung_run)
    result = run_step(
        "thermal", tmp_path / "verifier.py", ["--check"], tmp_path, tmp_path, 7
    )
    assert result["name"] == "thermal"
    assert result["status"] == "timeout"
    assert result["exit_code"] is None
    assert result["wall_seconds"] >= 0
    assert "Verifier exceeded 7s time limit" in (
        tmp_path / "thermal.log"
    ).read_text()



def test_two_independent_fixture_runs_have_identical_byte_replay(monkeypatch, tmp_path, capsys):
    """Identical synthetic replays match; this does NOT validate five original ZIPs."""
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first, second = tmp_path / "first", tmp_path / "second"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"
    result = compare_g5_runs(first, second)
    assert result["status"] == "matched"
    assert result["stream_mismatches"] == []
    assert result["provenance_mismatches"] == []
    assert result["g6_independent_ev_acceptance"] is False
    assert compare_g5_main(["--first", str(first), "--second", str(second)]) == 0
    assert '"matched"' in capsys.readouterr().out


def test_different_valid_source_stream_is_reported_not_silently_accepted(
    monkeypatch, tmp_path
):
    """Each original-runner attestation is valid, but replay bytes differ."""
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first = tmp_path / "first"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"

    def different_valid_runner(cmd, *, cwd, stdout, stderr, timeout, check):
        work = Path(cmd[cmd.index("--work-dir") + 1])
        make_fake_original_runner(work)
        stream = work / RUNTIME_FILES["battery"]
        records = [json.loads(line) for line in stream.read_text().splitlines()]
        records[0]["identity"]["source_id"] += "_independent_synthetic_run"
        stream.write_text("".join(json.dumps(x) + "\n" for x in records))
        summary_path = work / "summary.json"
        summary = json.loads(summary_path.read_text())
        summary["runtime_streams"] = bind_runtime_result_streams(work)
        summary_path.write_text(json.dumps(summary))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(scenario.subprocess, "run", different_valid_runner)
    second = tmp_path / "second"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"
    result = compare_g5_runs(first, second)
    assert result["status"] == "different"
    assert result["stream_mismatches"] == ["battery"]
    assert result["record_count_mismatches"] == []
    assert compare_g5_main(["--first", str(first), "--second", str(second)]) == 1


def test_changed_code_provenance_means_incomparable_not_reproducibility_failure(
    monkeypatch, tmp_path
):
    """Differences in source/code versions must not be called model nondeterminism."""
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first = tmp_path / "first"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"

    def different_code_runner(cmd, *, cwd, stdout, stderr, timeout, check):
        work = Path(cmd[cmd.index("--work-dir") + 1])
        make_fake_original_runner(work)
        path = work / "summary.json"
        summary = json.loads(path.read_text())
        summary["code_sha256"]["tests/synthetic_fixture.py"] = "c" * 64
        path.write_text(json.dumps(summary))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(scenario.subprocess, "run", different_code_runner)
    second = tmp_path / "second"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"
    result = compare_g5_runs(first, second)
    assert result["status"] == "incomparable"
    assert result["provenance_mismatches"] == ["code_sha256"]
    assert result["stream_mismatches"] == []


def test_replay_comparison_rejects_post_run_stream_tamper_and_same_dir(
    monkeypatch, tmp_path
):
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first, second = tmp_path / "first", tmp_path / "second"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"
    assert compare_g5_main(["--first", str(first), "--second", str(first)]) == 2
    with pytest.raises(ComparisonError, match="independent G5 run directories"):
        compare_g5_runs(first, first)
    stream = second / "component_run" / RUNTIME_FILES["thermal"]
    stream.write_bytes(stream.read_bytes() + b"\n")
    with pytest.raises(ComparisonError, match="stream changed"):
        compare_g5_runs(first, second)
    assert compare_g5_main(["--first", str(first), "--second", str(second)]) == 2


def test_replay_comparison_rejects_failed_or_missing_run(monkeypatch, tmp_path):
    patch_source_and_runner(monkeypatch, exit_code=1)
    source = source_folder(tmp_path)
    failed = tmp_path / "failed"
    assert scenario.run_scenario(MANIFEST, source, failed)["status"] == "failed"
    with pytest.raises(ComparisonError, match="does not represent"):
        compare_g5_runs(failed, tmp_path / "does_not_exist")



def test_different_installed_dependency_versions_are_incomparable(
    monkeypatch, tmp_path
):
    """An identical input/code hash is not sufficient if installed ML libs differ."""
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first = tmp_path / "dependency_first"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"

    def different_dependencies(cmd, *, cwd, stdout, stderr, timeout, check):
        work = Path(cmd[cmd.index("--work-dir") + 1])
        make_fake_original_runner(work)
        path = work / "summary.json"
        runner = json.loads(path.read_text())
        runner["dependency_versions"]["scikit-learn"] = "99.0.0-synthetic"
        path.write_text(json.dumps(runner))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(scenario.subprocess, "run", different_dependencies)
    second = tmp_path / "dependency_second"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"
    result = compare_g5_runs(first, second)
    assert result["status"] == "incomparable"
    assert result["provenance_mismatches"] == ["dependency_versions"]
    assert result["stream_mismatches"] == []


def test_missing_dependency_version_cannot_yield_replay_matched(
    monkeypatch, tmp_path
):
    """Old runner with unknown installed library versions fails closed."""
    patch_source_and_runner(monkeypatch)
    source = source_folder(tmp_path)
    first, second = tmp_path / "old_env_first", tmp_path / "old_env_second"
    assert scenario.run_scenario(MANIFEST, source, first)["status"] == "passed"
    assert scenario.run_scenario(MANIFEST, source, second)["status"] == "passed"

    old_runner = second / "component_run" / "summary.json"
    report = json.loads(old_runner.read_text())
    del report["dependency_versions"]
    old_runner.write_text(json.dumps(report))
    # Update the top and inventory summary hash bindings to represent a
    # self-consistent legacy format without dependency provenance.
    from healthcar.runtime_inventory import sha256_file
    original_hash = sha256_file(old_runner)
    inventory_path = second / "runtime_report" / "summary.json"
    inventory = json.loads(inventory_path.read_text())
    inventory["source_runner_summary_sha256"] = original_hash
    inventory_path.write_text(json.dumps(inventory))
    top_path = second / "summary.json"
    top = json.loads(top_path.read_text())
    top["runner_summary_sha256"] = original_hash
    top["inventory_summary_sha256"] = sha256_file(inventory_path)
    top_path.write_text(json.dumps(top))

    with pytest.raises(ComparisonError, match="dependency provenance"):
        compare_g5_runs(first, second)


def test_default_offline_timeout_is_1800_for_heavy_real_thermal_replay(monkeypatch, tmp_path):
    # The actual 90,579-snapshot / 362,316-result thermal source replay
    # exceeded the old 900s default. This validates only CLI dispatch timing,
    # not real five-package model throughput.
    commands = patch_source_and_runner(monkeypatch)
    report = scenario.run_scenario(MANIFEST, source_folder(tmp_path), tmp_path/"out")
    assert report["status"] == "passed"
    assert "--timeout" in commands[0]
    idx = commands[0].index("--timeout")
    assert commands[0][idx+1] == "1800"



def test_self_attested_output_missing_a_required_task_fails_full_g5_gate(
    monkeypatch, tmp_path
):
    """A well-hashed JSONL cannot quietly omit a declared runtime task."""
    def omit_charging_task_and_rebind(work):
        p = work / RUNTIME_FILES["charging"]
        events = [json.loads(line) for line in p.read_text().splitlines()]
        kept = [item for item in events
                if item["task"] != "session_technical_termination_risk"]
        assert len(kept) < len(events)
        p.write_text("".join(json.dumps(item) + "\n" for item in kept))
        path = work / "summary.json"
        runner = json.loads(path.read_text())
        runner["runtime_streams"] = bind_runtime_result_streams(work)
        path.write_text(json.dumps(runner))

    patch_source_and_runner(monkeypatch, mutation=omit_charging_task_and_rebind)
    out = tmp_path / "missing_required_task"
    result = scenario.run_scenario(MANIFEST, source_folder(tmp_path), out)
    assert result["status"] == "failed"
    assert result["stage"] == "runtime_output_validation"
    assert result["do_not_consume"] is True
    assert "task coverage missing/extra: charging" in result["error"]
    assert not (out / "runtime_report" / "report.md").exists()


def test_lab_soh_injection_cannot_claim_original_battery_g5_runtime(
    monkeypatch, tmp_path
):
    """The historical NASA SOH task is valid research but not this BMW runtime."""
    def append_lab_soh_as_if_it_ran(work):
        p = work / RUNTIME_FILES["battery"]
        lab = next(e for e in EVENTS if e["task"] == "lab_soh_forecast")
        with p.open("a") as stream:
            stream.write(json.dumps(adapt_result(deepcopy(lab))) + "\n")
        path = work / "summary.json"
        runner = json.loads(path.read_text())
        runner["runtime_streams"] = bind_runtime_result_streams(work)
        path.write_text(json.dumps(runner))

    patch_source_and_runner(monkeypatch, mutation=append_lab_soh_as_if_it_ran)
    out = tmp_path / "extra_battery_task"
    result = scenario.run_scenario(MANIFEST, source_folder(tmp_path), out)
    assert result["status"] == "failed"
    assert result["do_not_consume"] is True
    assert "task coverage missing/extra: battery" in result["error"]
    assert not (out / "runtime_report" / "report.md").exists()


@pytest.mark.parametrize("stop_status", ["failed", "timeout"])
def test_main_source_runner_blocks_expensive_following_steps_after_error(monkeypatch, stop_status):
    import run_component_checks as original_runner
    invoked = []

    def synthetic_step(name, script, args, cwd, logs, timeout):
        invoked.append(name)
        return {"name": name, "status": stop_status if name == "thermal_runtime" else "passed",
                "exit_code": None if stop_status == "timeout" else (1 if name == "thermal_runtime" else 0)}

    monkeypatch.setattr(original_runner, "run_step", synthetic_step)
    declarations = [
        (name, Path("/synthetic") / (name + ".py"), [], ROOT)
        for name in ["battery", "motor", "thermal_runtime", "charging_monitoring", "charging_runtime"]
    ]
    steps = original_runner.run_verifier_chain(declarations, Path("/synthetic"), 1800)
    assert invoked == ["battery", "motor", "thermal_runtime"]
    assert [s["status"] for s in steps] == [
        "passed", "passed", stop_status, "blocked", "blocked"
    ]
    assert all(s["exit_code"] is None and "thermal_runtime" in s["reason"]
               for s in steps[3:])


def test_main_source_runner_runs_every_step_if_everything_passes(monkeypatch):
    import run_component_checks as original_runner
    called = []

    def synthetic_step(name, script, args, cwd, logs, timeout):
        called.append(name)
        return {"name": name, "status": "passed", "exit_code": 0}

    monkeypatch.setattr(original_runner, "run_step", synthetic_step)
    declarations = [
        (name, Path("/synthetic") / (name + ".py"), [], ROOT)
        for name in ["battery", "motor_runtime", "thermal_runtime", "charging_runtime"]
    ]
    steps = original_runner.run_verifier_chain(declarations, Path("/synthetic"), 1800)
    assert called == ["battery", "motor_runtime", "thermal_runtime", "charging_runtime"]
    assert len(steps) == 4
    assert all(x["status"] == "passed" for x in steps)
