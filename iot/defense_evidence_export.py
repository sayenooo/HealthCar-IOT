"""Produce a minimal, shareable report from an explicit local defense run.

This checks recorded evidence, not physical vehicle accuracy or classroom compliance.
Never exports paths, credentials, raw measurements, operator names or reasons.
"""
import argparse
import json
from pathlib import Path
import re
import sys

from iot.product_research_view import research_state, COURSE_RECEIPTS


def report(root, mode):
    entry = next((row for row in research_state(root)["sources"]
                  if row["source"] == "paderborn"), {})
    course = entry.get("course", {})
    reviews = course.get("reviews", [])
    receipts = course.get("receipts")
    run_id = course.get("run_id")
    checks = {
        "run_identity_present": isinstance(run_id, str) and bool(re.fullmatch(r"[0-9a-f]{32}", run_id)),
        "historical_counts": (entry.get("received"), entry.get("results"), entry.get("notifications")) == (30, 30, 2),
        "receiver_inventory": receipts == COURSE_RECEIPTS,
        "ack_before_replay_end": course.get("live_ack_before_replay_end") is True,
        "inference_restart_parity": course.get("inference_restart_parity") is True,
        "delivery_retry_parity": course.get("delivery_retry_parity") is True,
        "approval_outcomes": sorted((r.get("decision"), r.get("executed")) for r in reviews
                                    if r.get("decision") in ("approve", "reject")
                                    and r.get("executed") in (0, 1)) == [("approve", 1), ("reject", 0)]
                             and len(reviews) == 2,
    }
    if mode == "automatic":
        checks["mode_and_acceptance"] = (entry.get("status") == "course_prefix_passed"
                                         and course.get("verified") is True)
    else:
        checks["mode_and_acceptance"] = (entry.get("status") == "manual_ready"
                                         and course.get("status") == "manual_ready"
                                         and course.get("automated_approval_test") is False)
    return {
        "scope": "Local recorded historical Paderborn evidence; not physical EV or classroom acceptance",
        "mode": mode,
        "status": "RECORDED_EVIDENCE_MATCH" if all(checks.values()) else "INCOMPLETE",
        "run_id": run_id if checks["run_identity_present"] else None,
        "counts": {k: entry.get(k) for k in ("received", "results", "notifications")},
        "receipts": {k: receipts.get(k, 0) for k in COURSE_RECEIPTS} if isinstance(receipts, dict) else None,
        "checks": checks,
        "classroom_contract_verified": False,
        "manual_browser_observation_required": mode == "manual",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--mode", choices=("automatic", "manual"), required=True)
    args = p.parse_args()
    result = report(args.run_dir, args.mode)
    print(json.dumps(result, indent=2))
    return int(result["status"] != "RECORDED_EVIDENCE_MATCH")


if __name__ == "__main__":
    sys.exit(main())
