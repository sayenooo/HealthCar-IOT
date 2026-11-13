"""Fail-closed, read-only prerequisite check for a canonical five-ZIP G5 run.

This command checks physical source ZIP digests and exact interpreter / installed
package versions before expensive extraction. It does not run, refit, or validate
any ML model. It cannot establish G5/G6 or physical EV scientific acceptance.
"""
import argparse
from importlib import metadata
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_component_checks import resolve_archives

REQUIRED = {
    "numpy": "2.3.5",
    "pandas": "2.2.3",
    "scipy": "1.17.0",
    "scikit-learn": "1.8.0",
    "joblib": "1.5.3",
    "pyarrow": "26.0.0",
    "xlrd": "2.0.1",
    "thrift": "0.25.0",
}
ALLOWED_PYTHON = {(3, 11), (3, 12)}


def evaluate(packages_dir, *, python_version=None, distribution_version=None,
             resolver=resolve_archives, root=ROOT):
    """Returns only aggregate source provenance, never source records or ZIPs."""
    if python_version is None:
        python_version = sys.version_info[:2]
    if distribution_version is None:
        distribution_version = metadata.version
    issues = []
    installed = {}
    for name, expected in REQUIRED.items():
        try:
            actual = distribution_version(name)
        except metadata.PackageNotFoundError:
            actual = None
        installed[name] = {"expected": expected, "actual": actual,
                           "matches": actual == expected}
        if actual != expected:
            issues.append("dependency_mismatch:" + name)

    if tuple(python_version) not in ALLOWED_PYTHON:
        issues.append("unsupported_python_version")
    registry_file = Path(root) / "components" / "research_packages.json"
    registry = json.loads(registry_file.read_text(encoding="utf-8"))["packages"]
    sources_ok = False
    path = Path(packages_dir)
    if not path.is_dir() or path.is_symlink():
        issues.append("unsafe_or_missing_packages_directory")
    else:
        try:
            resolved = resolver(path, registry)
            # Path-level integrity: the package resolver hashes bytes; the
            # source input cannot be a symlink to an external mutable target.
            if set(resolved) != set(registry) or any(
                not p.is_file() or p.is_symlink() for p in resolved.values()
            ):
                issues.append("incomplete_or_unsafe_source_archives")
            else:
                sources_ok = True
        except (ValueError, OSError):
            issues.append("missing_or_hash_mismatched_original_archives")
    ready = sources_ok and not issues
    return {
        "schema_version": "healthcar.g5_environment_preflight.v1",
        "status": "ready" if ready else "blocked",
        "do_not_consume": not ready,
        "original_sources_verified": sources_ok,
        "verified_original_package_count": len(registry) if sources_ok else 0,
        "python_version": ".".join(map(str, python_version)),
        "python_supported": tuple(python_version) in ALLOWED_PYTHON,
        "installed_packages": installed,
        "issues": issues,
        "next_action": "run_g5_offline_scenario" if ready else "repair_environment_or_sources",
        "models_executed": False,
        "g5_full_acceptance": False,
        "g6_engineering_accepted": False,
        "independent_physical_ev_validated": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None,
                        help="Optional new JSON result file outside the source ZIP directory")
    args = parser.parse_args(argv)
    result = evaluate(args.packages_dir)
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.report is not None:
        # Reject a pre-existing or dangling report link before path resolution.
        if args.report.is_symlink():
            parser.error("--report cannot be a symlink")
        output = args.report.resolve()
        source_dir = args.packages_dir.resolve()
        if (output.exists() or output.is_relative_to(source_dir)
                or output.parent.is_symlink() or not output.parent.is_dir()):
            parser.error("--report must be a new file outside the source directory")
        with output.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    print(payload, end="")
    return 0 if result["status"] == "ready" else 2


if __name__ == "__main__":
    raise SystemExit(main())
