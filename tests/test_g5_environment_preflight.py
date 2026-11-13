"""G5 preflight tests: no archive extraction or model invocation."""
import json
from pathlib import Path
import sys

import pytest
from importlib import metadata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from preflight_g5_environment import REQUIRED, evaluate, main


def fixture_root(tmp_path):
    root = tmp_path / "repository"
    (root / "components").mkdir(parents=True)
    names = ["battery", "motor", "inverter", "thermal", "charging"]
    (root / "components/research_packages.json").write_text(
        json.dumps({"packages": {k: {"sha256": k * 5} for k in names}}))
    source = tmp_path / "originals"
    source.mkdir()
    for name in names:
        (source / (name + ".zip")).write_bytes(b"opaque fixture")
    return root, source


def fake_resolve(path, registry):
    return {name: path / (name + ".zip") for name in registry}


def exact_version(name):
    return REQUIRED[name]


def test_preflight_accepts_only_complete_expected_environment(tmp_path):
    root, source = fixture_root(tmp_path)
    result = evaluate(source, root=root, resolver=fake_resolve,
                      python_version=(3, 12), distribution_version=exact_version)
    assert result["status"] == "ready"
    assert result["original_sources_verified"] is True
    assert result["verified_original_package_count"] == 5
    assert result["models_executed"] is False
    assert result["g5_full_acceptance"] is False
    assert result["independent_physical_ev_validated"] is False
    assert not result["issues"]


def test_unsupported_python_and_missing_dependencies_fail_closed(tmp_path):
    root, source = fixture_root(tmp_path)
    def version(name):
        if name == "pyarrow":
            raise metadata.PackageNotFoundError(name)
        if name == "numpy":
            return "0.0.0"
        return REQUIRED[name]
    result = evaluate(source, root=root, resolver=fake_resolve,
                      python_version=(3, 13), distribution_version=version)
    assert result["status"] == "blocked" and result["do_not_consume"]
    assert "unsupported_python_version" in result["issues"]
    assert "dependency_mismatch:pyarrow" in result["issues"]
    assert "dependency_mismatch:numpy" in result["issues"]


def test_missing_archive_does_not_report_five_verified(tmp_path):
    root, source = fixture_root(tmp_path)
    (source / "thermal.zip").unlink()
    result = evaluate(source, root=root, resolver=fake_resolve,
                      python_version=(3, 12), distribution_version=exact_version)
    assert result["status"] == "blocked"
    assert result["original_sources_verified"] is False
    assert "incomplete_or_unsafe_source_archives" in result["issues"]


def test_symlink_source_archive_denied_even_if_resolver_proposes_it(tmp_path):
    root, source = fixture_root(tmp_path)
    original = source / "battery.zip"
    moved = tmp_path / "mutable.zip"
    original.rename(moved)
    try:
        original.symlink_to(moved)
    except (OSError, NotImplementedError):
        pytest.skip("source filesystem does not permit symlinks")
    result = evaluate(source, root=root, resolver=fake_resolve,
                      python_version=(3, 12), distribution_version=exact_version)
    assert result["status"] == "blocked"
    assert "incomplete_or_unsafe_source_archives" in result["issues"]


def test_missing_package_directory_is_blocked_before_resolver(tmp_path):
    root, source = fixture_root(tmp_path)
    def forbidden(*_):
        raise AssertionError("must not resolve missing dir")
    result = evaluate(source / "nonexistent", root=root, resolver=forbidden,
                      python_version=(3, 12), distribution_version=exact_version)
    assert result["status"] == "blocked"
    assert "unsafe_or_missing_packages_directory" in result["issues"]


def test_bad_original_archive_hash_is_not_reclassified_as_ready(tmp_path):
    root, source = fixture_root(tmp_path)
    def broken(*_):
        raise ValueError("bad source sha")
    result = evaluate(source, root=root, resolver=broken,
                      python_version=(3, 12), distribution_version=exact_version)
    assert result["status"] == "blocked"
    assert "missing_or_hash_mismatched_original_archives" in result["issues"]
