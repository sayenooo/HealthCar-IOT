"""Local operator approval for simulated maintenance tickets; never vehicle control."""
import argparse
import json
from datetime import datetime, timezone
from iot.course_loop import require, message, topic, Link, deliver, open_db

def init_approvals(db):
    db.execute("""CREATE TABLE IF NOT EXISTS course_approvals (
        action_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, event_id TEXT NOT NULL,
        decision TEXT NOT NULL CHECK(decision IN ('approve','reject')),
        operator TEXT NOT NULL, reason TEXT NOT NULL, decided_at TEXT NOT NULL,
        executed INTEGER NOT NULL DEFAULT 0 CHECK(executed IN (0,1)))""")

def requests(db, run):
    rows = db.execute("""SELECT event_id,body FROM course_receipts
                        WHERE run_id=? AND stage='approval_request' ORDER BY rowid""", (run,)).fetchall()
    for row in rows:
        proposal = json.loads(row["body"])["payload"]
        review = db.execute("SELECT * FROM course_approvals WHERE action_id=?",
                              (proposal["action_id"],)).fetchone()
        yield dict(event_id=row["event_id"], proposal=proposal,
                   review=dict(review) if review else None)

def decide(db, run, action_id, decision, operator, reason):
    require(decision in {"approve", "reject"}, "invalid decision")
    require(isinstance(operator, str) and 0 < len(operator.strip()) <= 100, "operator required")
    require(isinstance(reason, str) and 0 < len(reason.strip()) <= 500, "reason required")
    with db:
        db.execute("BEGIN IMMEDIATE")
        matches = [r for r in requests(db, run) if r["proposal"]["action_id"] == action_id]
        require(len(matches) == 1, "unknown or ambiguous request")
        req = matches[0]
        require(req["review"] is None, "decision already recorded")
        db.execute("""INSERT INTO course_approvals
                   (action_id,run_id,event_id,decision,operator,reason,decided_at)
                   VALUES (?,?,?,?,?,?,?)""",
                   (action_id, run, req["event_id"], decision, operator.strip(),
                    reason.strip(), datetime.now(timezone.utc).isoformat()))

def execution_payload(row):
    return {"action_id": row["action_id"], "tool": "simulate_maintenance_ticket",
            "approval": {"operator": row["operator"], "reason": row["reason"],
                         "decided_at": row["decided_at"]},
            "informational_only": True, "simulation": True}

def validate_execution(db, run, event, payload):
    require(isinstance(payload, dict), "invalid execution")
    row = db.execute("SELECT * FROM course_approvals WHERE action_id=? AND run_id=? AND event_id=?",
                     (payload.get("action_id"), run, event)).fetchone()
    require(row is not None and row["decision"] == "approve" and not row["executed"],
            "no unconsumed local approval")
    require(payload == execution_payload(row), "execution differs from local approval")

def dispatch(db, run, host="127.0.0.1", port=1883):
    rows = db.execute("""SELECT * FROM course_approvals
                        WHERE run_id=? AND decision='approve' AND executed=0 ORDER BY rowid""", (run,)).fetchall()
    if not rows:
        return 0
    link = Link(host, port, topic(run, "ack"))
    try:
        for row in rows:
            msg = message(run, row["event_id"], "approved_action", execution_payload(row))
            deliver(link, run, msg)
            actual = db.execute("SELECT executed FROM course_approvals WHERE action_id=?",
                                (row["action_id"],)).fetchone()
            require(actual is not None and actual[0] == 1, "receiver did not commit execution")
        return len(rows)
    finally:
        link.close()

def main():
    from iot.course_loop import init_receiver
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("list", "approve", "reject", "dispatch"))
    p.add_argument("--db", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--action-id")
    p.add_argument("--operator")
    p.add_argument("--reason")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    args = p.parse_args()
    db = open_db(args.db)
    try:
        init_receiver(db)
        if args.command == "list":
            print(json.dumps(list(requests(db, args.run_id)), indent=2))
        elif args.command == "dispatch":
            print("ACKNOWLEDGED simulated executions:", dispatch(db, args.run_id, args.host, args.port))
        else:
            decide(db, args.run_id, args.action_id, args.command, args.operator, args.reason)
            print("Decision stored; approved requests require dispatch.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
