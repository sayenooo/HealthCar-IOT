"""Transactional advisory lifecycle. Never commands a vehicle or diagnoses failure."""
import json
from healthcar.component_results import ResultInputError
from iot.agent import stable_identity

POLICY="advisory-lifecycle-v1"
CLEAR_AFTER=3
MODES={"saved_result_playback","frozen_model_inference_on_historical_measurements"}

def require(condition,message):
    if not condition:
        raise ResultInputError(message)

def encode(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))

def init(db):
    # No commit: caller owns the transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS iot_advisory_state (
      mode TEXT NOT NULL, run_id TEXT NOT NULL, stream_id TEXT NOT NULL,
      task TEXT NOT NULL, horizon TEXT NOT NULL, last_sequence INTEGER NOT NULL,
      identity_json TEXT NOT NULL, state_json TEXT NOT NULL,
      PRIMARY KEY(mode,run_id,stream_id,task,horizon))""")
    db.execute("""CREATE TABLE IF NOT EXISTS iot_advisory_log (
      mode TEXT NOT NULL, run_id TEXT NOT NULL, stream_id TEXT NOT NULL,
      task TEXT NOT NULL, horizon TEXT NOT NULL, sequence INTEGER NOT NULL,
      component TEXT NOT NULL, transition TEXT NOT NULL, status TEXT NOT NULL,
      source_clock TEXT NOT NULL, recorded_at TEXT NOT NULL, detail_json TEXT NOT NULL,
      PRIMARY KEY(mode,run_id,stream_id,task,horizon,sequence))""")
    db.execute("CREATE INDEX IF NOT EXISTS advisory_log_recent ON iot_advisory_log(mode,run_id,recorded_at)")

def advance(previous,result,decision,sequence):
    require(decision["informational_only"] is True,"non-advisory action")
    flag=result["decision"]
    require(not flag["notification"] or decision["action"]=="early_warning","original notification suppressed")
    require(not flag["review"] or decision["action"] in {"early_warning","recommend_inspection"},"original review suppressed")
    old=previous or dict(status="monitoring",episode_start=None,peak="none",unflagged_streak=0,data_gap=False)
    state=dict(old)
    active=old["episode_start"] is not None
    transition=None
    if result["status"]!="available":
        require(decision["action"]=="request_observations","unavailable evidence requires observations")
        state.update(status="awaiting_data",data_gap=True,unflagged_streak=0)
        if not old["data_gap"]:
            transition="data_gap"
    elif flag["review"]:
        severity="warning" if flag["notification"] else "review"
        state.update(status="warning" if severity=="warning" or (active and old["peak"]=="warning") else "review",
                     episode_start=old["episode_start"] if active else sequence,
                     peak="warning" if severity=="warning" or (active and old["peak"]=="warning") else "review",
                     unflagged_streak=0,data_gap=False)
        if flag["notification"]:
            transition="model_notification"
        elif not active:
            transition="review_opened"
        elif old["data_gap"]:
            transition="review_after_gap"
        else:
            transition="review_continues"
    else:
        require(decision["action"]=="continue_monitoring","unexpected unflagged action")
        streak=old["unflagged_streak"]+1 if active else 0
        state.update(data_gap=False,unflagged_streak=streak)
        if active and streak>=CLEAR_AFTER:
            state.update(status="monitoring",episode_start=None,peak="none",unflagged_streak=0)
            transition="signal_subsided"
        elif active:
            state["status"]="reassessing"
            transition="reassessing"
        else:
            state["status"]="monitoring"
            if old["data_gap"]:
                transition="data_resumed"
    state["policy_version"]=POLICY
    state["last_action"]=decision["action"]
    state["last_reason"]=decision["reason"]
    return state,transition

def record(db,mode,run,stream,sequence,result,decision,recorded_at,measurement=None):
    """Call inside the result transaction, only for a newly inserted result."""
    require(mode in MODES,"unknown advisory mode")
    ident=result["identity"]
    task=result["task"]
    horizon=encode(result["prediction"]["horizon"])
    key=(mode,run,stream,task,horizon)
    prior=db.execute("SELECT last_sequence,identity_json,state_json FROM iot_advisory_state WHERE mode=? AND run_id=? AND stream_id=? AND task=? AND horizon=?",key).fetchone()
    previous=None
    identity=encode(stable_identity(result,measurement))
    if prior:
        require(prior["last_sequence"]<sequence and prior["identity_json"]==identity,"advisory sequence or identity mismatch")
        previous=json.loads(prior["state_json"])
    state,transition=advance(previous,result,decision,sequence)
    db.execute("""INSERT INTO iot_advisory_state VALUES (?,?,?,?,?,?,?,?)
      ON CONFLICT(mode,run_id,stream_id,task,horizon) DO UPDATE SET
      last_sequence=excluded.last_sequence, state_json=excluded.state_json""",(*key,sequence,identity,encode(state)))
    if transition:
        detail=dict(policy_version=POLICY,previous=previous,current=state,action=decision["action"],
                    reason=decision["reason"],recommendation=decision["recommendation"],
                    identity=ident,model_flags=result["decision"],informational_only=True,
                    caveat="Signal status is not a physical diagnosis or proof of repair.")
        db.execute("INSERT INTO iot_advisory_log VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (*key,sequence,ident["component"],transition,state["status"],encode(result["timing"]["as_of"]),recorded_at,encode(detail)))
    return state,transition
