"""Run ONLY original-ZIP Charging session-risk verification and frozen runtime.

Fast focused gate before two expensive G5 runs. Creates isolated extracted
working copy, never writes into original source ZIPs or old G5 outputs.
Success is scoped Charging verification, not a G5 12/12 or G6 acceptance.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_component_checks import (
    resolve_archives, extract_package, overlay_code, run_step, sha256
)

REF = "results/session_risk/healthcar_session_risk_results.jsonl"


def focused_replay(packages_dir, output_dir, *, timeout=1800):
    original_source = Path(packages_dir)
    raw_out = Path(output_dir)
    if (original_source.is_symlink() or raw_out.is_symlink()
            or not original_source.is_dir() or raw_out.exists()
            or not 0 < timeout <= 1800):
        raise ValueError("Unsafe, existing output, missing original ZIPs or invalid timeout")
    source = original_source.resolve()
    work = raw_out.resolve()
    if (not work.parent.is_dir() or
            work.is_relative_to(source) or source.is_relative_to(work)
            or work.is_relative_to(ROOT)):
        raise ValueError("Use a fresh output directory outside source and repository")
    registry = json.loads(
        (ROOT / "components/research_packages.json").read_text(encoding="utf-8")
    )["packages"]
    archives = resolve_archives(source, registry)
    if len(archives) != 5 or any(p.is_symlink() for p in archives.values()):
        raise ValueError("Five real original, non-symlink research ZIPs required")
    expected_zip_hash = registry["charging"]["sha256"]
    expected_reference_hash = json.loads(
        (ROOT / "components/charging/reference/runtime_sources.json")
        .read_text(encoding="utf-8")
    )["files_sha256"][REF]
    if sha256(archives["charging"]) != expected_zip_hash:
        raise ValueError("Pinned Charging archive hash mismatch")
    work.mkdir(exist_ok=False)
    report = {
        "status": "failed", "scope": "focused_charging_original_source_replay_only",
        "g5_full_acceptance": False, "g6_reproducibility": False,
        "independent_ev_fault_validation": False, "do_not_consume": True,
        "charging_package_sha256": expected_zip_hash,
        "pinned_session_reference_sha256": expected_reference_hash,
        "steps": [],
    }

    def save():
        (work / "summary.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
            + "\n", encoding="utf-8"
        )
    try:
        package = extract_package(
            archives["charging"], work / "packages",
            registry["charging"]["archive_root"]
        )
        code_hashes = overlay_code("charging", package, registry)
        report["code_sha256"] = code_hashes
        pinned = package / REF
        if sha256(pinned) != expected_reference_hash:
            raise ValueError("Original Charging reference lost SHA before verification")
        logs = work / "logs"
        logs.mkdir()
        commands = (
            ("charging_session_risk",
             package / "scripts/verify_session_risk.py", [], package),
            ("charging_runtime",
             ROOT / "scripts/verify_charging_saved_replay.py",
             ["--package-root", package, "--output", work / "charging_replay.json",
              "--runtime-output", work / "charging_runtime_results.jsonl"], ROOT),
        )
        for name, executable, args, cwd in commands:
            step = run_step(name, executable, args, cwd, logs, timeout)
            report["steps"].append(step)
            save()
            if step["status"] != "passed":
                report["failed_step"] = name
                save()
                return report
            if sha256(pinned) != expected_reference_hash:
                report["failed_step"] = "frozen_reference_integrity"
                save()
                raise ValueError("Charging reference content changed during focused replay")
            if name == "charging_session_risk":
                verification_file = package / "results/session_risk/verification_summary.json"
                if verification_file.is_symlink() or not verification_file.is_file():
                    raise ValueError("Charging source-bound verification report missing")
                verification = json.loads(verification_file.read_text(encoding="utf-8"))
                gate = verification.get("frozen_reference_gate")
                if (not isinstance(gate, dict)
                        or gate.get("reference_untouched") is not True
                        or gate.get("strict_nonprobability_fields") is not True
                        or gate.get("reference_sha256") != expected_reference_hash
                        or gate.get("numeric_abs_tolerance") != 1e-12
                        or gate.get("reference_rows") != verification.get("test_model_replay_rows")
                        or not isinstance(gate.get("max_numeric_abs_difference"), (int, float))
                        or not 0 <= gate["max_numeric_abs_difference"] <= 1e-12):
                    raise ValueError("Charging strict frozen reference gate attestation missing")
                report["reference_gate"] = gate
                save()
        report["status"] = "passed"
        report["do_not_consume"] = True  # Not full G5/G6 acceptance.
        report["charging_session_risk_verified"] = True
        report["charging_runtime_verified"] = True
        report["original_reference_immutable"] = True
        save()
        return report
    except (ValueError, OSError, TypeError, KeyError) as exc:
        report["error_type"] = type(exc).__name__
        report["stage"] = "charging_focused_replay_exception"
        save()
        return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packages-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=1800)
    args = p.parse_args(argv)
    try:
        report = focused_replay(args.packages_dir, args.output_dir,
                                timeout=args.timeout)
    except (ValueError, OSError) as exc:
        print("Charging focused run BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps({
        "status": report["status"],
        "scope": report["scope"],
        "steps": [{"name": s["name"], "status": s["status"]}
                  for s in report["steps"]],
        "g5_full_acceptance": report["g5_full_acceptance"],
        "g6_reproducibility": report["g6_reproducibility"],
        "do_not_consume": report["do_not_consume"],
        "summary_file": str(args.output_dir / "summary.json"),
    }, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
