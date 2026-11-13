"""Canonical, fail-closed one-command G5 original-source research verification.

Preflight runs first and rejects wrong interpreter, missing scientific packages,
or any source archive hash mismatch BEFORE output allocation or model loading.
No scientific acceptance is inferred from engineering completion.
"""
import argparse
import json
from pathlib import Path
import sys

from preflight_g5_environment import evaluate
from run_g5_offline_scenario import run_scenario
from healthcar.g5_reproducibility import evidence

def execute(manifest, packages_dir, output_dir, *, timeout=1800,
            checker=evaluate, runner=run_scenario, attestor=evidence):
    """Return a small, source-redacted status without model-level details."""
    if type(timeout) is not int or not 0 < timeout <= 1800:
        raise ValueError("timeout must be a positive integer <= 1800")
    # Check aliases BEFORE resolve(): a dangling output symlink can
    # otherwise disappear and redirect a run to an unintended location.
    raw_manifest = Path(manifest)
    original_sources = Path(packages_dir)
    raw_destination = Path(output_dir)
    if any(p.is_symlink() for p in (raw_manifest, original_sources, raw_destination)):
        raise ValueError("G5 manifest, source and output symlinks are forbidden")
    destination = raw_destination.resolve()
    if destination.exists():
        raise ValueError("output directory already exists; no overwrite")
    preflight = checker(packages_dir)
    if (not isinstance(preflight, dict)
            or preflight.get("status") != "ready"
            or preflight.get("original_sources_verified") is not True
            or preflight.get("verified_original_package_count") != 5
            or preflight.get("python_supported") is not True
            or preflight.get("issues") != []
            or preflight.get("do_not_consume") is not False):
        return {
            "status": "blocked",
            "do_not_consume": True,
            "stage": "canonical_environment_or_original_source_preflight",
            "issues": preflight.get("issues", ["invalid_preflight_attestation"])
                       if isinstance(preflight, dict) else ["invalid_preflight_attestation"],
            "g5_full_acceptance": False,
            "g6_engineering_accepted": False,
        }
    result = runner(manifest, packages_dir, output_dir, step_timeout=timeout)
    if not isinstance(result, dict):
        raise ValueError("G5 original-source runner returned invalid status")
    passed = (result.get("status") == "passed"
              and result.get("pinned_original_component_verifiers_completed") is True
              and result.get("post_run_inventory_completed") is True)
    verified = False
    if passed:
        try:
            # Never trust only the in-memory runner status. The independent
            # read-only attestor reopens the persisted original twelve-step
            # summary, all five source-bound streams, their runtime inventory,
            # model/code/dependency identity and source registry hashes.
            proof = attestor(destination)
            verified = (isinstance(proof, dict)
                        and proof.get("streams") == result.get("runtime_result_sha256_as_consumed")
                        and proof.get("record_counts") == result.get("runtime_result_record_counts")
                        and isinstance(proof.get("streams"), dict)
                        and len(proof["streams"]) == 5
                        and isinstance(proof.get("record_counts"), dict)
                        and len(proof["record_counts"]) == 5)
        except (ValueError, TypeError, KeyError, OSError):
            verified = False
    return {
        "status": "passed" if passed and verified else "failed",
        "do_not_consume": not (passed and verified),
        "stage": (result.get("stage", "unknown") if not passed or verified
                  else "post_run_evidence_attestation_failed"),
        "post_run_evidence_verified": verified,
        "g5_full_acceptance": False,
        "g6_engineering_accepted": False,
        "original_five_verifiers_completed": passed and verified,
        "post_run_inventory_completed": passed and verified,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--packages-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args(argv)
    try:
        answer = execute(args.manifest, args.packages_dir, args.output_dir, timeout=args.timeout)
    except (ValueError, OSError, TypeError) as exc:
        print("G5 CANONICAL VERIFICATION BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(answer, sort_keys=True, indent=2))
    return 0 if answer["status"] == "passed" else 2 if answer["status"] == "blocked" else 1


if __name__ == "__main__":
    raise SystemExit(main())
