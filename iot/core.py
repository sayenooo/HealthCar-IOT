"""Validated MQTT result envelopes, stateful advisory agent, atomic persistence."""
import hashlib
import json
import sqlite3
import re
from datetime import datetime, timezone
from pathlib import Path
from healthcar.component_results import adapt_result, ResultInputError
from iot.agent import decide_context, WINDOW
from iot.actions import init as init_actions, record as record_action

SCHEMA = "healthcar.iot.event.v1"
TOPIC = "healthcar/v1/results/"
MODE = "saved_result_playback"
ID = re.compile(r"[A-Za-z0-9_-]{1,100}")

def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

def utcnow():
    return datetime.now(timezone.utc).isoformat()

def require(condition, message):
    if not condition:
        raise ResultInputError(message)

def envelope(run_id, stream_id, sequence, event):
    return dict(schema_version=SCHEMA, mode=MODE, run_id=run_id, stream_id=stream_id,
                sequence=sequence, published_at=utcnow(), event=event)

def validate(message, topic):
    require(isinstance(message, dict) and set(message) == {"schema_version","mode","run_id","stream_id","sequence","published_at","event"}, "invalid envelope")
    require(message["schema_version"] == SCHEMA and message["mode"] == MODE, "unsupported envelope version or mode")
    for key in ("run_id", "stream_id"):
        require(isinstance(message[key], str) and ID.fullmatch(message[key]), "invalid identifier")
    require(type(message["sequence"]) is int and message["sequence"] >= 1, "invalid sequence")
    require(isinstance(message["published_at"], str), "invalid publish clock")
    stamp = datetime.fromisoformat(message["published_at"])
    require(stamp.utcoffset() is not None, "publish clock must be timezone aware")
    result = adapt_result(message["event"])
    require(topic == TOPIC + result["identity"]["component"], "MQTT topic/component mismatch")
    require(result["timing"]["as_of"] is not None, "source clock unavailable")
    return result

def decide(result, previous=None):
    """Evidence-bound deterministic agent. Reassesses each received result."""
    decision = result["decision"]
    if result["status"] == "unavailable":
        action, reason = "request_observations", result["unavailable_reason"]
        recommendation = "Obtain sufficient valid observations before reassessing."
    elif decision["notification"]:
        action, reason = "early_warning", "original_model_notification"
        recommendation = decision["recommendation"]
    elif decision["review"]:
        action, reason = "recommend_inspection", "original_model_review"
        recommendation = decision["recommendation"]
    else:
        action, reason = "continue_monitoring", "no_original_review_flag"
        recommendation = "Continue monitoring; absence of a review flag does not establish health."
    return dict(action=action, reason=reason, recommendation=recommendation,
                prior_action=previous["action"] if previous else None,
                changed=previous is None or previous["action"] != action,
                evidence=dict(task=result["task"], status=result["status"],
                              review=decision["review"], notification=decision["notification"],
                              model=result["model"], original_recommendation=decision["recommendation"]),
                cycle=["observe","analyze","decide","act","reassess"],
                informational_only=True)

def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS iot_events (
      run_id TEXT NOT NULL, stream_id TEXT NOT NULL, sequence INTEGER NOT NULL,
      component TEXT NOT NULL, task TEXT NOT NULL, horizon TEXT NOT NULL,
      identity TEXT NOT NULL, source_clock TEXT NOT NULL, clock_basis TEXT NOT NULL,
      payload_hash TEXT NOT NULL, received_at TEXT NOT NULL, published_at TEXT NOT NULL,
      result_json TEXT NOT NULL, decision_json TEXT NOT NULL,
      PRIMARY KEY (run_id, stream_id, sequence))""")
    db.execute("CREATE INDEX IF NOT EXISTS iot_task_history ON iot_events(run_id,stream_id,task,horizon,sequence)")
    init_actions(db)
    db.commit()
    return db

def ingest(db, message, topic):
    result = validate(message, topic)
    run, stream, sequence = (message[k] for k in ("run_id","stream_id","sequence"))
    fingerprint = hashlib.sha256(encode(message["event"]).encode()).hexdigest()
    ident, timing = result["identity"], result["timing"]
    horizon = encode(result["prediction"]["horizon"])
    clock = timing["as_of"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT payload_hash FROM iot_events WHERE run_id=? AND stream_id=? AND sequence=?",
                         (run,stream,sequence)).fetchone()
        if old:
            require(old["payload_hash"] == fingerprint, "conflicting duplicate")
            return False
        last = db.execute("SELECT sequence,identity,clock_basis FROM iot_events WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT 1",
                          (run,stream)).fetchone()
        require(sequence == (last["sequence"]+1 if last else 1), "sequence gap or reversal")
        if last:
            require(last["identity"] == encode(ident) and last["clock_basis"] == timing["time_basis"], "stream identity or clock changed")
        previous = db.execute("SELECT source_clock,decision_json FROM iot_events WHERE run_id=? AND stream_id=? AND task=? AND horizon=? ORDER BY sequence DESC LIMIT 1",
                              (run,stream,result["task"],horizon)).fetchone()
        if previous:
            prior_clock = json.loads(previous["source_clock"])
            if isinstance(clock,str):
                require(datetime.fromisoformat(clock) > datetime.fromisoformat(prior_clock), "non-increasing task clock")
            else:
                require(clock > prior_clock, "non-increasing task clock")
        history=db.execute("SELECT result_json FROM iot_events WHERE run_id=? AND stream_id=? AND task=? AND horizon=? AND sequence<? ORDER BY sequence DESC LIMIT ?",(run,stream,result["task"],horizon,sequence,WINDOW-1)).fetchall()
        action=decide_context(result,[json.loads(r["result_json"]) for r in reversed(history)],json.loads(previous["decision_json"]) if previous else None)
        db.execute("INSERT INTO iot_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (run,stream,sequence,ident["component"],result["task"],horizon,
                    encode(ident),encode(clock),timing["time_basis"],fingerprint,utcnow(),
                    message["published_at"],encode(result),encode(action)))
        record_action(db,MODE,run,stream,sequence,result,action,utcnow())
    return True
