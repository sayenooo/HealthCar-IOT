"""Validate source-measurement envelopes separately from saved model results."""
import hashlib
import math
import re
from datetime import datetime
from iot.core import encode,require,utcnow,ID
from iot.sensors import SCHEMA,TOPIC_PREFIX,SOURCES,MOTOR_SOURCES,component_for,inverter_manifest
from iot.grid_sensors import GRID_SOURCES,validate_grid
from iot import session_sensors as sessions

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS iot_measurements (
      run_id TEXT NOT NULL, stream_id TEXT NOT NULL, sequence INTEGER NOT NULL,
      source_clock NOT NULL, identity TEXT NOT NULL, fingerprint TEXT NOT NULL,
      received_at TEXT NOT NULL, payload TEXT NOT NULL,
      PRIMARY KEY(run_id,stream_id,sequence))""")
    db.commit()

def ingest_measurement(db,msg,topic):
    require(isinstance(msg,dict),"invalid measurement envelope")
    expected={"schema_version","component","source","asset_id","stream_id","sequence","source_clock","clock_basis","representation","measurements","provenance","run_id","published_at"}
    if msg.get("component") in {"motor","inverter","thermal","charging"}:
        expected.add("context")
    require(set(msg)==expected,"invalid measurement envelope")
    require(msg["schema_version"]==SCHEMA,"invalid measurement schema")
    require(isinstance(msg["source"],str) and msg["source"] in SOURCES,"unknown source")
    source=msg["source"]
    require(msg["component"]==component_for(source) and topic==TOPIC_PREFIX+msg["component"],"invalid measurement topic/component")
    path,basis,representation,fields=SOURCES[source]
    require(msg["clock_basis"]==basis and msg["representation"]==representation,"wrong source semantics")
    for key in ("run_id","stream_id","asset_id"):
        require(isinstance(msg[key],str) and ID.fullmatch(msg[key]),"invalid identity")
    require(msg["stream_id"].startswith(msg["source"]+"_"),"source stream mismatch")
    require(type(msg["sequence"]) is int and msg["sequence"]>=1,"invalid sequence")
    clock=msg["source_clock"]
    if source in GRID_SOURCES or source==sessions.SOURCE:
        pass # source-specific clock and context checked below
    elif source=="igbt":
        ctx=msg["context"]
        require(isinstance(ctx,dict) and set(ctx)=={"device_id","session_id","source_member","switching_capture"} and ctx["switching_capture"] is True,"invalid IGBT context")
        manifest=inverter_manifest()
        session=next((s for s in manifest["sessions"] if s["session_id"]==ctx["session_id"]),None)
        require(session is not None and ctx["device_id"]==session["device_id"] and ctx["source_member"]==session["source_member"],"invalid IGBT source identity")
        require(msg["asset_id"]=="NASA_IGBT_"+session["device_id"] and msg["stream_id"]=="igbt_"+session["session_id"].replace(" ","_"),"invalid IGBT stream")
        require(type(clock) in (int,float) and math.isfinite(clock) and clock>=0,"invalid IGBT clock")
    elif source=="paderborn":
        ctx=msg["context"]
        require(isinstance(ctx,dict) and set(ctx)=={"source_member","condition_id","source_datetime"} and all(isinstance(v,str) and v for v in ctx.values()),"invalid motor context")
        require(isinstance(clock,str) and datetime.strptime(ctx["source_datetime"],"%d.%m.%Y %H:%M:%S").isoformat()==clock,"invalid source clock")
        bearing=msg["asset_id"].removeprefix("PADERBORN_")
        require(msg["stream_id"]=="paderborn_"+bearing+"_"+ctx["condition_id"],"invalid bearing/regime stream")
        require(msg["asset_id"]=="PADERBORN_"+bearing and re.fullmatch(re.escape(bearing+"/"+ctx["condition_id"]+"_"+bearing+"_")+r"[1-9][0-9]*\.mat",ctx["source_member"]),"invalid motor identity")
    else:
        require(type(clock) in (int,float) and math.isfinite(clock) and clock>=0,"invalid source clock")
        if source=="nasa":
            require(msg["asset_id"]=="NASA_LAB_"+msg["stream_id"].removeprefix("nasa_") and float(clock).is_integer() and clock==msg["sequence"],"invalid NASA identity or cycle")
        if source=="pronostia":
            ctx=msg["context"]
            require(isinstance(ctx,dict) and set(ctx)=={"source_file"} and isinstance(ctx["source_file"],str) and re.fullmatch(r"acc_[0-9]{5}\.csv",ctx["source_file"]),"invalid vibration record")
            require(msg["asset_id"]=="PRONOSTIA_"+msg["stream_id"].removeprefix("pronostia_"),"invalid motor identity")
    require(isinstance(msg["published_at"],str) and datetime.fromisoformat(msg["published_at"]).utcoffset() is not None,"invalid publish timestamp")
    values=msg["measurements"]
    if source not in GRID_SOURCES:
        require(isinstance(values,dict) and set(values)==set(fields) and all(type(v) in (float,int) and math.isfinite(v) for v in values.values()),"invalid measurement channels")
    p=msg["provenance"]
    require(isinstance(p,dict) and set(p)=={"path","sha256","line"} and p["path"]==path and isinstance(p["sha256"],str) and re.fullmatch("[a-f0-9]{64}",p["sha256"]) and type(p["line"]) is int and p["line"]>=2,"invalid provenance")
    if source in GRID_SOURCES:
        validate_grid(msg)
    if source==sessions.SOURCE:
        sessions.validate_session(msg)
    if source=="igbt":
        require(p["sha256"]==manifest["files_sha256"][path],"unpinned IGBT source hash")
        require(values["capture_index"]>=0 and float(values["capture_index"]).is_integer(),"invalid capture index")
        require(clock==values["epoch"]-session["start_epoch"] and 0<=values["epoch"]-values["setting_epoch"]<=60,"inconsistent IGBT clocks")
    key=(msg["run_id"],msg["stream_id"],msg["sequence"])
    identity=encode([msg["source"],msg["asset_id"],basis,representation,p["sha256"]])
    fingerprint=hashlib.sha256(encode({k:v for k,v in msg.items() if k!="published_at"}).encode()).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT fingerprint FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence=?",key).fetchone()
        if old:
            require(old["fingerprint"]==fingerprint,"conflicting measurement duplicate")
            return False
        last=db.execute("SELECT sequence,source_clock,identity,payload FROM iot_measurements WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT 1",key[:2]).fetchone()
        require(msg["sequence"]==(last["sequence"]+1 if last else 1),"measurement sequence gap")
        if last:
            require(last["identity"]==identity,"measurement identity conflict")
            if source==sessions.SOURCE:
                import json
                require(sessions.event_order(msg)>sessions.event_order(json.loads(last["payload"])),"session chronology mismatch")
            elif source=="paderborn":
                import json
                prior=json.loads(last["payload"])
                require((clock,msg["context"]["source_member"])>(prior["source_clock"],prior["context"]["source_member"]),"measurement clock or member conflict")
                require(not db.execute("SELECT 1 FROM iot_measurements WHERE run_id=? AND stream_id=? AND json_extract(payload,'$.context.source_member')=?",(key[0],key[1],msg["context"]["source_member"])).fetchone(),"duplicate source member")
            else:
                require(clock>last["source_clock"],"measurement clock conflict")
        if source=="igbt":
            require(not db.execute("SELECT 1 FROM iot_measurements WHERE run_id=? AND stream_id=? AND json_extract(payload,'$.measurements.capture_index')=?",(key[0],key[1],values["capture_index"])).fetchone(),"duplicate IGBT capture")
        db.execute("INSERT INTO iot_measurements VALUES (?,?,?,?,?,?,?,?)",(*key,msg["source_clock"],identity,fingerprint,utcnow(),encode(msg)))
    return True
