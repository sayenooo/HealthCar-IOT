"""One-command pinned five-component OFFLINE research verification and report.

This invokes existing model/source-bound research verifiers, NOT live vehicle
monitoring or a joined physical-EV inference pipeline. Source-to-model tasks
remain independent and G5/G6 scientific acceptance stays unchanged.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from healthcar.component_results import TASKS
from healthcar.runtime_inventory import (
    RUNTIME_FILES, REQUIRED_STEPS, run as inspect_runtime_outputs,
)
from run_component_checks import resolve_archives

SCHEMA = "healthcar.g5_pinned_offline_scenario.v1"
MODE = "pinned_five_component_source_bound_verification"
MAX_MANIFEST_BYTES = 65536
MAX_TIMEOUT_PER_STEP = 1800

# The Battery laboratory-cell SOH card exists in the global task registry but
# this offline executable only produces the BMW voltage inference stream.
NOT_EXECUTED_IN_OFFLINE_SCENARIO = frozenset({"lab_soh_forecast"})


class ScenarioError(ValueError):
    """Invalid scenario or unsupported source/model verification scope."""


def require(condition, message):
    if not condition:
        raise ScenarioError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def expected_component_contracts(registry):
    return {
        component: {
            "component": component,
            "source_package_sha256": registry[component]["sha256"],
            "runtime_results_filename": RUNTIME_FILES[component],
            "supported_tasks": sorted(
                task for task, spec in TASKS.items() if spec.component == component
            ),
            "physical_asset_types": sorted({
                spec.asset_type for spec in TASKS.values()
                if spec.component == component
            }),
            "time_bases": sorted({
                spec.time_basis for spec in TASKS.values()
                if spec.component == component
            }),
        }
        for component in RUNTIME_FILES
    }


def load_scenario(manifest_path, registry):
    p = Path(manifest_path)
    require(p.is_file() and not p.is_symlink() and
            0 < p.stat().st_size <= MAX_MANIFEST_BYTES,
            "missing, unsafe or oversized scenario manifest")
    raw = p.read_bytes()
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ScenarioError("invalid scenario JSON") from exc
    require(isinstance(data, dict) and
            set(data) == {"schema_version", "mode", "components"},
            "unknown or missing scenario top-level keys")
    require(data["schema_version"] == SCHEMA and data["mode"] == MODE,
            "wrong G5 scenario version/mode")
    got = data["components"]
    require(isinstance(got, list) and len(got) == len(RUNTIME_FILES) and
            all(isinstance(item, dict) for item in got),
            "must declare exactly five source-bound component contracts")
    expected = expected_component_contracts(registry)
    seen = set()
    for item in got:
        require(set(item) == set(next(iter(expected.values()))),
                "unknown or missing component contract fields")
        name = item.get("component")
        require(isinstance(name, str) and name in expected and name not in seen,
                "unknown or duplicate component")
        seen.add(name)
        require(item == expected[name],
                "source package SHA/task/asset/clock contract mismatch: " + name)
    require(seen == set(expected), "missing original component")
    return data, hashlib.sha256(raw).hexdigest()


def _write_summary(destination, content):
    (destination / "summary.json").write_text(
        json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def run_scenario(manifest, packages_dir, output_dir, *, step_timeout=1800):
    """Fail closed; no output directory created until source hashes pass."""
    require(type(step_timeout) is int and 0 < step_timeout <= MAX_TIMEOUT_PER_STEP,
            "invalid component verifier timeout")
    # Do not hide symlink aliases through resolve(), including broken output
    # links that could otherwise cause files to be created at a different path.
    raw_manifest, raw_source, raw_output = Path(manifest), Path(packages_dir), Path(output_dir)
    require(not any(p.is_symlink() for p in (raw_manifest, raw_source, raw_output)),
            "G5 manifest, original source directory and output aliases are forbidden")
    manifest = raw_manifest.resolve()
    packages_dir, output_dir = raw_source.resolve(), raw_output.resolve()
    require(packages_dir.is_dir() and not packages_dir.is_symlink(),
            "original package directory must exist")
    require(output_dir != packages_dir and
            not output_dir.is_relative_to(packages_dir) and
            not packages_dir.is_relative_to(output_dir),
            "output must be separate from source package directory")
    require(not output_dir.exists(), "output directory already exists")
    registry = json.loads(
        (ROOT / "components" / "research_packages.json").read_text()
    )["packages"]
    require(isinstance(registry, dict) and set(registry) == set(RUNTIME_FILES),
            "source package registry changed unexpectedly")
    declaration, manifest_sha = load_scenario(manifest, registry)

    # Real original archive SHA-256 preflight BEFORE allocating an output run.
    # This is the same authoritative verifier as the original full runner.
    try:
        archives = resolve_archives(packages_dir, registry)
    except ValueError as exc:
        raise ScenarioError("original source packages not verified: " + str(exc)) from exc
    require(set(archives) == set(registry), "incomplete original package hashes")

    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "logs").mkdir()
    result = {
        "schema_version": SCHEMA,
        "mode": MODE,
        "status": "failed",
        "stage": "component_execution",
        "manifest_sha256": manifest_sha,
        "source_package_sha256_verified": {
            name: registry[name]["sha256"] for name in sorted(registry)
        },
        "components_requested": sorted(RUNTIME_FILES),
        "scenario_declares_supported_tasks": {
            item["component"]: item["supported_tasks"]
            for item in declaration["components"]
        },
        "tasks_not_executed_by_scenario": {
            item["component"]: sorted(
                set(item["supported_tasks"]) & NOT_EXECUTED_IN_OFFLINE_SCENARIO
            )
            for item in declaration["components"]
        },
        "pinned_original_component_verifiers_completed": False,
        "post_run_inventory_completed": False,
        "one_physical_ev_across_sources": False,
        "fully_integrated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "new_scientific_model_metrics": False,
        "execution_environment": {
            "python_version": platform.python_version(),
            "os": platform.system(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "logical_cpu_count": os.cpu_count(),
        },
    }
    _write_summary(output_dir, result)
    work = output_dir / "component_run"
    log_file = output_dir / "logs" / "component_verification.log"
    command = [
        sys.executable, str(ROOT / "scripts" / "run_component_checks.py"),
        "--packages-dir", str(packages_dir), "--work-dir", str(work),
        "--timeout", str(step_timeout),
    ]

    execution_start = time.perf_counter()
    try:
        with log_file.open("w", encoding="utf8") as log:
            try:
                # Each verifier has a per-stage timeout. Bound the complete
                # subprocess even if it hangs outside a verifier step.
                finished = subprocess.run(
                    command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                    timeout=step_timeout * (len(REQUIRED_STEPS) + 1) + 300,
                    check=False,
                )
                result["component_runner_exit_code"] = finished.returncode
            except subprocess.TimeoutExpired:
                result["error"] = "component verification exceeded overall timeout"
                result["stage"] = "component_timeout"
                return result

        if finished.returncode != 0:
            result["error"] = "original five-component verifier returned nonzero; see local log"
            return result

        # Defend against stale/swapped runner summaries even after the
        # authoritative preflight: the original runner must attest exactly
        # those same five package digests, not merely well-formed hashes.
        result["stage"] = "runner_summary_validation"
        attested = json.loads((work / "summary.json").read_text())
        require(
            isinstance(attested, dict) and
            isinstance(attested.get("packages"), dict) and
            {name: entry.get("sha256") for name, entry
             in attested["packages"].items() if isinstance(entry, dict)}
            == {name: registry[name]["sha256"] for name in registry},
            "original verifier package hashes differ from scenario preflight",
        )
        # Independently verify successful twelve-step runner status and every
        # task result through the existing API.
        result["stage"] = "runtime_output_validation"
        inventory = inspect_runtime_outputs(
            work, output_dir / "runtime_report", require_stream_binding=True
        )
        if inventory["status"] != "passed":
            result["error"] = "runtime result inventory failed; see its local summary"
            return result
        result["pinned_original_component_verifiers_completed"] = True
        result["post_run_inventory_completed"] = True
        result["runner_summary_sha256"] = digest(work / "summary.json")
        result["inventory_summary_sha256"] = digest(
            output_dir / "runtime_report" / "summary.json"
        )
        result["runtime_result_record_counts"] = {
            f["component"]: f["records"] for f in inventory["files"]
        }
        result["runtime_result_sha256_as_consumed"] = {
            f["component"]: f["sha256_as_consumed"] for f in inventory["files"]
        }
        result["observed_tasks_by_component"] = {
            name: sorted({
                g["task"] for g in inventory["source_task_groups"]
                if g["component"] == name
            })
            for name in sorted(RUNTIME_FILES)
        }
        for name, tasks in result["observed_tasks_by_component"].items():
            expected = (
                set(result["scenario_declares_supported_tasks"][name])
                - NOT_EXECUTED_IN_OFFLINE_SCENARIO
            )
            require(set(tasks) == expected,
                    "runtime inventory task coverage missing/extra: " + name)
        result["status"] = "passed"
        result["stage"] = "complete_source_separated_offline_verification"
        return result
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result["error"] = "fail-closed source/model orchestration: " + str(exc)
        return result
    finally:
        # Monotonic offline wall time: runner + inventory; excludes the preflight
        # archive hashing that occurs before creating this output directory.
        # Not live EV inference latency or a peak-memory measurement.
        result["execution_wall_seconds_excluding_archive_preflight"] = round(
            time.perf_counter() - execution_start, 6
        )
        # A failed manifest never becomes a successful combined report.
        # On any failure the old files remain local diagnostics only.
        if result["status"] != "passed":
            result["do_not_consume"] = True
            # The inventory may have written a plausible-looking report before
            # the stricter cross-component task-coverage gate rejected the run.
            # Never leave this report behind as seemingly accepted evidence.
            (output_dir / "runtime_report" / "report.md").unlink(missing_ok=True)
        _write_summary(output_dir, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--packages-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args(argv)
    try:
        summary = run_scenario(
            args.manifest, args.packages_dir, args.output_dir,
            step_timeout=args.timeout,
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print("G5 SCENARIO BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps({
        "status": summary["status"],
        "stage": summary["stage"],
        "original_five_verifiers_completed":
            summary["pinned_original_component_verifiers_completed"],
        "inventory_completed": summary["post_run_inventory_completed"],
        "error": summary.get("error"),
    }, indent=2))
    return 0 if summary["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
