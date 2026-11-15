"""Read-only two-run reproducibility check for five separate G5 research streams.

Compares two *previously completed* pinned-source runs. No models are run,
no sources are merged into one EV and no scientific validation is inferred.
"""
import hashlib
import json
from pathlib import Path

from healthcar.runtime_inventory import (
    RUNTIME_FILES, sha256_file, validate_runner_summary,
)

SCENARIO_SCHEMA = "healthcar.g5_pinned_offline_scenario.v1"
REPRODUCIBILITY_DISTRIBUTIONS = frozenset((
    "numpy", "pandas", "scipy", "scikit-learn",
    "joblib", "pyarrow", "xlrd", "thrift", "threadpoolctl",
))
MAX_SUMMARY_BYTES = 10 * 1024 * 1024

# These five archive hashes were independently reattested from original
# owner-Library ZIP bytes, 5/5 SHA256 and all 411 ZIP-member CRC checks on
# 15 Nov 2026. Pin outside the mutable repo registry for receipt audit.
INDEPENDENT_FIVE_ARCHIVE_SHA256 = {
    "battery": "e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6",
    "motor": "d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472",
    "inverter": "5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343",
    "thermal": "6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4",
    "charging": "9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160",
}


class ComparisonError(ValueError):
    """Run is missing, failed, incomplete or altered since its own attestation."""


def require(condition, message):
    if not condition:
        raise ComparisonError(message)


def reject_duplicate_json_keys(pairs):
    """Never let later duplicate receipt fields hide an earlier failed status."""
    obj = {}
    for key, value in pairs:
        require(key not in obj, "duplicate JSON object key in research receipt")
        obj[key] = value
    return obj


def reject_nonfinite_json_constant(value):
    """Python's permissive NaN/Infinity are not valid JSON evidence."""
    raise ComparisonError("invalid nonfinite JSON constant: " + value)


def read_json_file(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and
            0 < path.stat().st_size <= MAX_SUMMARY_BYTES,
            "missing, unsafe or oversized run report: " + path.name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"),
                          object_pairs_hook=reject_duplicate_json_keys,
                          parse_constant=reject_nonfinite_json_constant)
    except (ValueError, UnicodeError, OSError) as exc:
        raise ComparisonError("invalid JSON report: " + path.name) from exc
    require(isinstance(data, dict), "invalid report object: " + path.name)
    return data


def file_binding(path):
    require(path.is_file() and not path.is_symlink(), "missing/unsafe stream: " + path.name)
    h = hashlib.sha256()
    size, count, tail = 0, 0, b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            count += chunk.count(b"\n")
            h.update(chunk)
            tail = chunk[-1:]
    require(size > 0 and count > 0 and tail == b"\n",
            "empty or unframed stream: " + path.name)
    return {"file": path.name, "sha256": h.hexdigest(),
            "bytes": size, "records": count}


def require_independent_source_archive_pins(observed):
    """Reject a self-consistent but substituted original five-ZIP registry."""
    require(isinstance(observed, dict) and
            observed == INDEPENDENT_FIVE_ARCHIVE_SHA256,
            "original five research package hashes differ from independent frozen evidence")


def evidence(run_dir):
    run_dir = Path(run_dir)
    require(run_dir.is_dir() and not run_dir.is_symlink(), "missing/unsafe run directory")
    top_path = run_dir / "summary.json"
    original_path = run_dir / "component_run" / "summary.json"
    inventory_path = run_dir / "runtime_report" / "summary.json"
    top = read_json_file(top_path)
    require(top.get("schema_version") == SCENARIO_SCHEMA and
            top.get("status") == "passed" and
            top.get("stage") == "complete_source_separated_offline_verification" and
            top.get("pinned_original_component_verifiers_completed") is True and
            top.get("post_run_inventory_completed") is True and
            top.get("fully_integrated") is False and
            top.get("g5_full_acceptance") is False and
            top.get("g6_independent_ev_acceptance") is False,
            "G5 summary does not represent a completed source-separated offline run")

    # Existing strict runner validator checks the ordered 12/12 verifier
    # statuses and the five versioned original-stream attestations.
    require(original_path.is_file() and not original_path.is_symlink(),
            "missing or unsafe original runner summary")
    # The canonical runner validator uses plain json.loads() and can accept
    # repeated keys or non-standard NaN/Infinity. Parse the exact saved runner
    # bytes with our strict reader FIRST, then let the existing semantic
    # 12-stage/source-stream verifier check the same path. No model is run.
    read_json_file(original_path)
    try:
        original = validate_runner_summary(original_path, require_stream_binding=True)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        raise ComparisonError("invalid original runner attestation: " + str(exc)) from exc
    require(top.get("runner_summary_sha256") == sha256_file(original_path),
            "original runner summary changed after G5 reporting")

    inventory = read_json_file(inventory_path)
    require(top.get("inventory_summary_sha256") == sha256_file(inventory_path) and
            inventory.get("status") == "passed" and
            inventory.get("runtime_streams_bound_to_original_runner") is True and
            inventory.get("fully_integrated") is False and
            inventory.get("source_runner_summary_sha256") == sha256_file(original_path),
            "runtime inventory changed or does not attest the runner")

    expected = sorted(RUNTIME_FILES)
    source_hashes = {name: original["packages"][name]["sha256"] for name in expected}
    require_independent_source_archive_pins(source_hashes)
    require(top.get("source_package_sha256_verified") == source_hashes and
            inventory.get("source_package_sha256") == source_hashes,
            "source package provenance differs across run reports")
    registry = read_json_file(
        Path(__file__).resolve().parents[2] / "components" / "research_packages.json"
    )["packages"]
    require(set(registry) == set(expected) and
            source_hashes == {k: registry[k]["sha256"] for k in expected},
            "source package hashes are not the frozen five-package registry")

    counts, hashes = {}, {}
    inventory_files = inventory.get("files")
    require(isinstance(inventory_files, list) and len(inventory_files) == 5 and
            all(isinstance(x, dict) and x.get("component") in RUNTIME_FILES
                for x in inventory_files) and
            {x["component"] for x in inventory_files} == set(expected),
            "runtime inventory is incomplete")
    inv_files = {x["component"]: x for x in inventory_files}
    for component in expected:
        path = run_dir / "component_run" / RUNTIME_FILES[component]
        actual = file_binding(path)
        require(actual == original["runtime_streams"][component],
                "stream changed after original runner: " + component)
        require(inv_files[component].get("sha256_as_consumed") == actual["sha256"] and
                inv_files[component].get("records") == actual["records"],
                "stream differs from runtime inventory: " + component)
        counts[component] = actual["records"]
        hashes[component] = actual["sha256"]
    require(top.get("runtime_result_sha256_as_consumed") == hashes and
            top.get("runtime_result_record_counts") == counts,
            "top-level stream hashes/counts differ from verified contents")

    code = original.get("code_sha256")
    python = original.get("python")
    require(isinstance(code, dict) and len(code) > 0 and
            all(isinstance(k, str) and k and isinstance(v, str) and
                len(v) == 64 and all(c in "0123456789abcdef" for c in v)
                for k, v in code.items()) and
            isinstance(python, str) and python,
            "original code/Python provenance missing; comparison is not trustworthy")
    dependencies = original.get("dependency_versions")
    require(isinstance(dependencies, dict) and
            set(dependencies) == REPRODUCIBILITY_DISTRIBUTIONS and
            all(isinstance(version, str) and version.strip()
                for version in dependencies.values()),
            "original installed dependency provenance missing or incomplete")
    manifest = top.get("manifest_sha256")
    require(isinstance(manifest, str) and len(manifest) == 64 and
            all(c in "0123456789abcdef" for c in manifest),
            "missing scenario manifest digest")
    return {"manifest_sha256": manifest, "source_package_sha256": source_hashes,
            "code_sha256": code, "python": python, "dependency_versions": dependencies,
            "streams": hashes, "record_counts": counts}


def compare(first, second):
    """Only two distinct completed runs can establish a replay match."""
    require(Path(first).resolve() != Path(second).resolve(),
            "two independent G5 run directories are required")
    left, right = evidence(first), evidence(second)
    provenance = (
        "manifest_sha256", "source_package_sha256", "code_sha256",
        "python", "dependency_versions",
    )
    differences = [name for name in provenance if left[name] != right[name]]
    result = {
        "schema_version": "healthcar.g5_two_run_comparison.v1",
        "status": "incomparable" if differences else "matched",
        "source_separated": True,
        "same_physical_ev": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "compared_components": sorted(RUNTIME_FILES),
        "provenance_mismatches": differences,
        "stream_mismatches": [],
        "record_count_mismatches": [],
        "interpretation": "Engineering byte-level replay comparison only; not scientific EV validation",
    }
    if differences:
        return result
    result["stream_mismatches"] = sorted(
        name for name in RUNTIME_FILES
        if left["streams"][name] != right["streams"][name]
    )
    result["record_count_mismatches"] = sorted(
        name for name in RUNTIME_FILES
        if left["record_counts"][name] != right["record_counts"][name]
    )
    if result["stream_mismatches"] or result["record_count_mismatches"]:
        result["status"] = "different"
    return result
