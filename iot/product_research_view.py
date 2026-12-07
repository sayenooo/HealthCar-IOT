"""Read-only product research panel; never associates a lab asset with gateway input."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

SOURCES=("bmw","nasa","paderborn","pronostia","igbt","thermal_grid","charging_grid","session_risk")
COURSE_RECEIPTS = {"event": 30, "decision": 30, "action": 30, "approval_request": 2, "approved_action": 1}

def course_evidence(work):
    """Read evidence only from the isolated course output, never write its databases."""
    summary = {}
    try:
        summary = json.loads((work / "course-summary.json").read_text(encoding="utf-8"))
        if not isinstance(summary, dict):
            summary = {}
    except (OSError, ValueError):
        pass
    receipts = None
    actions = []
    reviews = []
    path = work / "course-receiver.sqlite3"
    if path.is_file():
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
                db.execute("PRAGMA query_only=ON")
                receipts = {stage: count for stage, count in db.execute(
                    "SELECT stage, COUNT(*) FROM course_receipts GROUP BY stage")}
        except sqlite3.Error:
            pass
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
                db.execute("PRAGMA query_only=ON")
                db.row_factory = sqlite3.Row
                rows = db.execute("""SELECT stage, event_id, body FROM course_receipts
                    WHERE stage IN ('approval_request','action')
                    ORDER BY (stage='approval_request') DESC, rowid DESC LIMIT 8""").fetchall()
                for row in rows:
                    payload = json.loads(row["body"])["payload"]
                    actions.append(dict(stage=row["stage"], event_id=row["event_id"],
                        action_id=payload.get("action_id"), tool=payload.get("tool"),
                        risk=payload.get("risk"), message=payload.get("message")))
                for row in db.execute("""SELECT action_id,decision,operator,reason,executed
                        FROM course_approvals ORDER BY rowid LIMIT 8"""):
                    reviews.append(dict(row))
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            pass
    prefix = summary.get("prefix")
    if not isinstance(prefix, dict):
        prefix = {}
    verified = (summary.get("status") == "course_prefix_passed"
                and all(summary.get(key) is True for key in (
                    "live_ack_before_replay_end", "inference_restart_parity",
                    "delivery_retry_parity", "automated_approval_test"))
                and all(prefix.get(key) == 30 for key in ("received", "results", "reference_matches"))
                and prefix.get("notifications") == 2 and receipts == COURSE_RECEIPTS
                and sorted((r["decision"], r["executed"]) for r in reviews) == [("approve", 1), ("reject", 0)])
    return {
        "verified": verified,
        "scope": "Historical laboratory bearing MQTT course run; not vehicle telemetry",
        "receipts": receipts,
        "actions": actions,
        "reviews": reviews,
        "status": summary.get("status"),
        "run_id": summary.get("run_id"),
        "live_ack_before_replay_end": summary.get("live_ack_before_replay_end") is True,
        "inference_restart_parity": summary.get("inference_restart_parity") is True,
        "delivery_retry_parity": summary.get("delivery_retry_parity") is True,
        "automated_approval_test": summary.get("automated_approval_test") is True,
        "classroom_contract_verified": summary.get("classroom_contract_verified") is True,
    }


def research_state(root):
    if root is None:
        return {"enabled":False,"sources":[]}
    sources=[]
    for source in SOURCES:
        work=Path(root)/source
        path=work/"iot.sqlite3"
        ledger=Path(root)/(source+".json")
        status=None
        error=None
        course=False
        if ledger.is_file():
            try:
                metadata=json.loads(ledger.read_text(encoding="utf-8"))
                if not isinstance(metadata, dict): raise ValueError("Invalid ledger")
                course=metadata.get("kind")=="course_mqtt"
                status=metadata["status"]
                error=metadata.get("error")
            except (OSError,ValueError,KeyError): status="initializing"
        if not path.is_file():
            if status:
                if course and status == "course_prefix_passed":
                    status = "acceptance evidence incomplete"
                sources.append(dict(source=source,status=status,error=error,recent=[],alerts=[]))
            continue
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
                db.row_factory=sqlite3.Row
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
                count=db.execute("SELECT COUNT(*) FROM iot_inference").fetchone()[0]
                received=db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0]
                warnings=db.execute("SELECT COUNT(*) FROM iot_inference WHERE json_extract(result_json,'$.decision.notification')=1").fetchone()[0]
                def items(condition):
                    rows=db.execute("SELECT stream_id,sequence,result_json,decision_json,computed_at FROM iot_inference "+condition+" ORDER BY rowid DESC LIMIT 12").fetchall()
                    return [dict(stream=r["stream_id"],sequence=r["sequence"],result=json.loads(r["result_json"]),agent=json.loads(r["decision_json"]),computed_at=r["computed_at"]) for r in rows]
                recent=items("")
                alerts=items("WHERE json_extract(result_json,'$.decision.notification')=1")
            complete=(work/"complete.json").is_file()
            sources.append(dict(source=source,status=status or ("computed" if complete else "partial / not confirmed complete"),error=error,received=received,results=count,notifications=warnings,recent=recent,alerts=alerts))
        except (sqlite3.Error,ValueError,OSError):
            sources.append(dict(source=source,status="failed" if status=="failed" else "initializing or unavailable",error=error,recent=[],alerts=[]))
        if course and sources and sources[-1]["source"] == source:
            entry = sources[-1]
            evidence = course_evidence(work)
            evidence["verified"] = bool(evidence["verified"] and entry.get("received") == 30
                                        and entry.get("results") == 30 and entry.get("notifications") == 2)
            entry["course"] = evidence
            if entry["status"] == "course_prefix_passed" and not evidence["verified"]:
                entry["status"] = "acceptance evidence incomplete"
    return {"enabled":True,"scope":"Independent historical assets; freshly executed research models, not vehicle fault diagnosis","sources":sources}
