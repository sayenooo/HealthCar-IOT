"""Explicitly enabled localhost review operations for the isolated course demo."""
import json
from pathlib import Path
from contextlib import closing
from iot.course_loop import open_db
from iot.course_approval import decide, dispatch


def manual_context(root):
    if root is None:
        raise ValueError("No isolated course run configured")
    root = Path(root)
    work = root / "paderborn"
    try:
        ledger = json.loads((root / "paderborn.json").read_text(encoding="utf-8"))
        summary = json.loads((work / "course-summary.json").read_text(encoding="utf-8"))
        if (ledger.get("kind") != "course_mqtt" or ledger.get("status") != "manual_ready"
                or summary.get("status") != "manual_ready"
                or summary.get("automated_approval_test") is not False
                or not all(summary.get(key) is True for key in (
                    "live_ack_before_replay_end", "inference_restart_parity", "delivery_retry_parity"))
                or not isinstance(summary.get("run_id"), str)):
            raise ValueError("Manual review is not ready")
    except (OSError, ValueError, AttributeError) as exc:
        raise ValueError("Manual review is not ready") from exc
    target = work / "course-receiver.sqlite3"
    if not target.is_file():
        raise ValueError("Receiver evidence is missing")
    return target, summary["run_id"]


def operate(root, body, port):
    if not isinstance(body, dict):
        raise ValueError("Expected an object")
    target, run = manual_context(root)
    if body.get("run_id") != run:
        raise ValueError("Run mismatch; refresh the evidence")
    operation = body.get("operation")
    with closing(open_db(target)) as db:
        if operation == "review" and set(body) == {
                "operation", "run_id", "action_id", "decision", "operator", "reason"}:
            if not isinstance(body["action_id"], str):
                raise ValueError("Invalid action identifier")
            decide(db, run, body["action_id"], body["decision"], body["operator"], body["reason"])
            return {"recorded": True}
        if operation == "dispatch" and set(body) == {"operation", "run_id"}:
            return {"acknowledged": dispatch(db, run, host="127.0.0.1", port=port)}
        raise ValueError("Invalid review operation")
