"""Read-only post-hoc verification of a completed G5/G6 two-replay receipt.

Reopens both existing source-separated runs through the canonical SHA-256
attestor. Runs no model, changes no output, and cannot approve physical-EV
failure validation or full G5/G6 science gates.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from healthcar.g5_reproducibility import ComparisonError, compare, read_json_file
from healthcar.runtime_inventory import RUNTIME_FILES

REQUIRED_RECEIPT = {
    "schema_version": "healthcar.g5_two_source_replays.v1",
    "status": "matched",
    "stage": "both_original_five_archive_replays_and_byte_comparison",
    "scope": "two_original_source_separated_research_replays",
    "runs_completed": 2,
    "do_not_consume": False,
    "source_separated": True,
    "scoped_g6_reproducibility": True,
    "g5_full_acceptance": False,
    "g6_independent_ev_acceptance": False,
    "independent_physical_ev_fault_validation": False,
}


def inspect_saved(output_root, *, comparator=compare):
    """Fail closed unless the receipt AND both saved runs independently attest."""
    root = Path(output_root)
    if not root.is_dir() or root.is_symlink():
        raise ComparisonError("missing or unsafe two-run directory")
    receipt = read_json_file(root / "two_run_summary.json")
    for name, expected in REQUIRED_RECEIPT.items():
        actual = receipt.get(name)
        if type(actual) is not type(expected) or actual != expected:
            raise ComparisonError("unverified receipt field: " + name)
    if any(name in receipt for name in ("failed_run", "error_type", "error")):
        raise ComparisonError("receipt retains failed-run markers")

    # The canonical comparison validates the stream files themselves. Check
    # every intermediate report directory too: a symlinked component_run or
    # runtime_report could otherwise point outside this saved evidence tree.
    # Never normalize, follow or repair a suspicious evidence layout.
    for index in (1, 2):
        run_dir = root / f"original_run_{index}"
        for candidate in (run_dir, run_dir / "component_run",
                          run_dir / "runtime_report"):
            if not candidate.is_dir() or candidate.is_symlink():
                raise ComparisonError("missing or unsafe saved evidence directory")

    proof = comparator(root / "original_run_1", root / "original_run_2")
    if (not isinstance(proof, dict) or proof.get("status") != "matched"
            or proof.get("source_separated") is not True
            or proof.get("same_physical_ev") is not False
            or proof.get("g5_full_acceptance") is not False
            or proof.get("g6_independent_ev_acceptance") is not False
            or proof.get("compared_components") != sorted(RUNTIME_FILES)
            or any(proof.get(name) != [] for name in (
                "provenance_mismatches", "stream_mismatches",
                "record_count_mismatches"))):
        raise ComparisonError("saved run streams/provenance did not reattest")

    return {
        "status": "verified_scoped_engineering_reproducibility",
        "do_not_consume": False,
        "runs_reverified": 2,
        "separate_original_sources": len(RUNTIME_FILES),
        "same_physical_ev": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "independent_physical_ev_fault_validation": False,
        "note": "Read-only recomparison of saved sources, hashes, counts and provenance; no model run",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = inspect_saved(args.output_root)
    except (ComparisonError, ValueError, TypeError, KeyError, OSError) as exc:
        # Do not print private directories, source names or row contents.
        result = {"status": "failed", "do_not_consume": True,
                  "reason": "saved_evidence_not_verified",
                  "error_type": type(exc).__name__}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "verified_scoped_engineering_reproducibility" else 1


if __name__ == "__main__":
    raise SystemExit(main())
