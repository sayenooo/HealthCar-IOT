"""Opt-in MQTT delivery of committed fresh-inference events and advisory actions."""
import argparse
import hashlib
import json
import queue
import re
import sqlite3
import threading
import time
from iot.agent_tools import build_plan
from iot.course_contract import namespace, broker_settings, validate_envelope

SCHEMA = "healthcar.course.message.v1"
STAGES = {"event", "decision", "action", "approval_request", "approved_action"}
HEX = re.compile(r"[0-9a-f]{64}")
RUN = re.compile(r"[A-Za-z0-9_-]{1,100}")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def topic(run, stage):
    require(isinstance(run, str) and RUN.fullmatch(run), "invalid run")
    require(stage in STAGES | {"ack"}, "invalid stage")
    return f"{namespace()}/{run}/{stage}"

def message(run, event_id, stage, payload):
    topic(run, stage)
    require(stage in STAGES and HEX.fullmatch(event_id), "invalid message identity")
    body = dict(schema=SCHEMA, run_id=run, event_id=event_id, stage=stage, payload=payload)
    return dict(body, message_id=digest(body))

def messages(result, decision, *, run_id, stream_id, sequence):
    plan = build_plan(result, decision, run_id=run_id, stream_id=stream_id, sequence=sequence)
    event = plan["event_id"]
    yield message(run_id, event, "event", {"key": plan["key"], "result": result})
    yield message(run_id, event, "decision", {"decision": decision, "plan": plan})
    for proposal in plan["proposals"]:
        stage = "approval_request" if proposal["approval_required"] else "action"
        yield message(run_id, event, stage, proposal)

def open_db(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    return db

def init_receiver(db):
    db.execute("""CREATE TABLE IF NOT EXISTS course_receipts (
        message_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, event_id TEXT NOT NULL,
        stage TEXT NOT NULL, body TEXT NOT NULL)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS course_single_stage
        ON course_receipts(run_id,event_id,stage) WHERE stage IN ('event','decision')""")
    from iot.course_approval import init_approvals
    init_approvals(db)
    db.commit()

def receive(db, run, received_topic, msg):
    validate_envelope(msg)
    require(isinstance(msg, dict) and set(msg) ==
            {"schema", "run_id", "event_id", "stage", "payload", "message_id"}, "invalid message")
    require(msg["schema"] == SCHEMA and msg["run_id"] == run, "schema/run mismatch")
    stage, event, mid = msg["stage"], msg["event_id"], msg["message_id"]
    require(isinstance(event, str) and HEX.fullmatch(event), "invalid event")
    require(stage in STAGES and received_topic == topic(run, stage), "topic mismatch")
    require(mid == digest({k: v for k, v in msg.items() if k != "message_id"}), "message hash mismatch")
    payload = msg["payload"]
    body = canonical(msg)
    with db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT body FROM course_receipts WHERE message_id=?", (mid,)).fetchone()
        if previous:
            require(previous["body"] == body, "conflicting duplicate")
        else:
            def prior(kind):
                row = db.execute("""SELECT body FROM course_receipts
                    WHERE run_id=? AND event_id=? AND stage=?""", (run, event, kind)).fetchone()
                require(row is not None, "missing prerequisite " + kind)
                return json.loads(row["body"])["payload"]
            if stage == "event":
                key = payload["key"]
                require(key["run_id"] == run and digest(key) == event, "event identity mismatch")
                require(key["task"] == payload["result"]["task"] and
                        key["horizon"] == payload["result"]["prediction"]["horizon"], "event key mismatch")
            elif stage == "decision":
                evidence = prior("event")
                key = evidence["key"]
                expected = build_plan(evidence["result"], payload["decision"],
                                      run_id=run, stream_id=key["stream_id"], sequence=key["sequence"])
                require(expected == payload["plan"] and expected["event_id"] == event,
                        "decision plan mismatch")
            elif stage == "approved_action":
                from iot.course_approval import validate_execution
                validate_execution(db, run, event, payload)
            else:
                proposals = prior("decision")["plan"]["proposals"]
                require(payload in proposals, "action not proposed")
                if stage == "action":
                    require(payload["risk"] in {"LOW", "MEDIUM"} and
                            payload["approval_required"] is False and payload["status"] == "ready",
                            "high-risk or non-ready action blocked")
                else:
                    require(payload["risk"] == "HIGH" and payload["approval_required"] is True and
                            payload["status"] == "pending_approval", "invalid approval request")
            db.execute("INSERT INTO course_receipts VALUES (?,?,?,?,?)", (mid, run, event, stage, body))
            if stage == "approved_action":
                db.execute("UPDATE course_approvals SET executed=1 WHERE action_id=?", (payload["action_id"],))
    return {"schema": "healthcar.course.ack.v1", "run_id": run, "message_id": mid,
            "event_id": event, "stage": stage, "status": "stored"}

class Link:
    def __init__(self, host, port, subscription):
        import paho.mqtt.client as mqtt
        self.inbox = queue.Queue(maxsize=1000)
        self.ready = threading.Event()
        settings = broker_settings(host, port)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        if settings["username"] is not None:
            self.client.username_pw_set(settings["username"], settings["password"])
        if settings["tls"]:
            self.client.tls_set(ca_certs=settings["ca_file"])
            self.client.tls_insecure_set(False)
        def on_connect(client, userdata, flags, reason, properties):
            self.ready.clear()
            if not reason.is_failure:
                client.subscribe(subscription, qos=1)
        def on_subscribe(client, userdata, mid, reasons, properties):
            if reasons and not any(r.is_failure for r in reasons):
                self.ready.set()
        def on_message(client, userdata, msg):
            if not msg.retain and len(msg.payload) <= 1024 * 1024:
                try:
                    self.inbox.put_nowait((msg.topic, msg.payload))
                except queue.Full:
                    pass
        self.client.on_connect = on_connect
        self.client.on_subscribe = on_subscribe
        self.client.on_message = on_message
        self.client.connect(host, port, 30)
        self.client.loop_start()
        if not self.ready.wait(10):
            self.close()
            raise RuntimeError("MQTT subscription not ready")

    def publish(self, destination, payload):
        info = self.client.publish(destination, canonical(payload), qos=1, retain=False)
        info.wait_for_publish(timeout=5)
        if not info.is_published():
            raise TimeoutError("broker PUBACK missing")

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()

def deliver(link, run, msg, attempts=3, timeout=3):
    expected = {"schema": "healthcar.course.ack.v1", "run_id": run,
                "message_id": msg["message_id"], "event_id": msg["event_id"],
                "stage": msg["stage"], "status": "stored"}
    for _ in range(attempts):
        link.publish(topic(run, msg["stage"]), msg)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                received_topic, raw = link.inbox.get(timeout=max(0, deadline-time.monotonic()))
            except queue.Empty:
                break
            try:
                ack = json.loads(raw)
            except (ValueError, UnicodeError):
                continue
            if received_topic == topic(run, "ack") and ack == expected:
                return
    raise TimeoutError("receiver acknowledgement missing: " + msg["message_id"])

def receiver(args):
    db = open_db(args.db)
    init_receiver(db)
    link = None
    try:
        link = Link(args.host, args.port, f"{namespace()}/{args.run_id}/+")
        print("READY: course action receiver", flush=True)
        while True:
            destination, raw = link.inbox.get()
            if destination == topic(args.run_id, "ack"):
                continue
            try:
                ack = receive(db, args.run_id, destination, json.loads(raw))
            except (ValueError, KeyError, TypeError, AttributeError, sqlite3.IntegrityError) as exc:
                print("REJECTED:", str(exc), flush=True)
                continue
            link.publish(topic(args.run_id, "ack"), ack)
            print("STORED", ack["stage"], ack["message_id"], flush=True)
    finally:
        if link:
            link.close()
        db.close()

def sender(args):
    db = open_db(args.db)
    db.execute("""CREATE TABLE IF NOT EXISTS course_sender_cursor
                  (run_id TEXT PRIMARY KEY, last_rowid INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS course_sender_namespace
                  (run_id TEXT PRIMARY KEY, prefix TEXT NOT NULL)""")
    with db:
        db.execute("INSERT OR IGNORE INTO course_sender_namespace VALUES (?,?)", (args.run_id, namespace()))
        require(db.execute("SELECT prefix FROM course_sender_namespace WHERE run_id=?", (args.run_id,)).fetchone()[0] == namespace(), "run already bound to different MQTT namespace; use fresh run/database")
    cursor_row = db.execute("SELECT last_rowid FROM course_sender_cursor WHERE run_id=?",
                            (args.run_id,)).fetchone()
    cursor = cursor_row[0] if cursor_row else 0
    link = None
    try:
        link = Link(args.host, args.port, topic(args.run_id, "ack"))
        print("READY: course sender", flush=True)
        while True:
            rows = db.execute("""SELECT rowid,stream_id,sequence,result_json,decision_json
                FROM iot_inference WHERE run_id=? AND rowid>? ORDER BY rowid LIMIT 32""",
                              (args.run_id, cursor)).fetchall()
            for row in rows:
                for msg in messages(json.loads(row["result_json"]), json.loads(row["decision_json"]),
                                    run_id=args.run_id, stream_id=row["stream_id"], sequence=row["sequence"]):
                    deliver(link, args.run_id, msg)
                    print("ACK", msg["stage"], msg["message_id"], flush=True)
                with db:
                    db.execute("""INSERT INTO course_sender_cursor VALUES (?,?)
                        ON CONFLICT(run_id) DO UPDATE SET last_rowid=MAX(last_rowid,excluded.last_rowid)""",
                               (args.run_id, row["rowid"]))
                cursor = row["rowid"]
            if not rows:
                if args.once:
                    return
                time.sleep(.2)
    finally:
        if link:
            link.close()
        db.close()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("sender", "receiver"))
    p.add_argument("--db", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--once", action="store_true")
    args = p.parse_args()
    topic(args.run_id, "ack")
    if args.role == "receiver" and args.once:
        p.error("--once is sender-only")
    (sender if args.role == "sender" else receiver)(args)

if __name__ == "__main__":
    main()
