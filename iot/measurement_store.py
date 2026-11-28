"""Validate source-measurement envelopes separately from saved model results."""
import hashlib
import math
import re
from datetime import datetime
from iot.core import encode,require,utcnow,ID
from iot.sensors import SCHEMA,TOPIC,SOURCES

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS iot_measurements (
      run_id TEXT NOT NULL, stream_id TEXT NOT NULL, sequence INTEGER NOT NULL,
      source_clock REAL NOT NULL, identity TEXT NOT NULL, fingerprint TEXT NOT NULL,
      received_at TEXT NOT NULL, payload TEXT NOT NULL,
      PRIMARY KEY(run_id,stream_id,sequence))""")
    db.commit()

def ingest_measurement(db,msg,topic):
    require(isinstance(msg,dict) and set(msg)=={"schema_version","component","source","asset_id","stream_id","sequence","source_clock","clock_basis","representation","measurements","provenance","run_id","published_at"},"invalid measurement envelope")
    require(topic==TOPIC and msg["schema_version"]==SCHEMA and msg["component"]=="battery","invalid measurement topic/schema")
    require(isinstance(msg["source"],str) and msg["source"] in SOURCES,"unknown source")
    path,basis,representation,fields=SOURCES[msg["source"]]
    require(msg["clock_basis"]==basis and msg["representation"]==representation,"wrong source semantics")
    for key in ("run_id","stream_id","asset_id"):
        require(isinstance(msg[key],str) and ID.fullmatch(msg[key]),"invalid identity")
    require(msg["stream_id"].startswith(msg["source"]+"_"),"source stream mismatch")
    require(type(msg["sequence"]) is int and msg["sequence"]>=1,"invalid sequence")
    require(type(msg["source_clock"]) in (int,float) and math.isfinite(msg["source_clock"]) and msg["source_clock"]>=0,"invalid source clock")
    require(isinstance(msg["published_at"],str) and datetime.fromisoformat(msg["published_at"]).utcoffset() is not None,"invalid publish timestamp")
    values=msg["measurements"]
    require(isinstance(values,dict) and set(values)==set(fields) and all(type(v) in (float,int) and math.isfinite(v) for v in values.values()),"invalid measurement channels")
    p=msg["provenance"]
    require(isinstance(p,dict) and set(p)=={"path","sha256","line"} and p["path"]==path and isinstance(p["sha256"],str) and re.fullmatch("[a-f0-9]{64}",p["sha256"]) and type(p["line"]) is int and p["line"]>=2,"invalid provenance")
    key=(msg["run_id"],msg["stream_id"],msg["sequence"])
    identity=encode([msg["source"],msg["asset_id"],basis,representation,p["sha256"]])
    fingerprint=hashlib.sha256(encode({k:v for k,v in msg.items() if k!="published_at"}).encode()).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT fingerprint FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence=?",key).fetchone()
        if old:
            require(old["fingerprint"]==fingerprint,"conflicting measurement duplicate")
            return False
        last=db.execute("SELECT sequence,source_clock,identity FROM iot_measurements WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT 1",key[:2]).fetchone()
        require(msg["sequence"]==(last["sequence"]+1 if last else 1),"measurement sequence gap")
        if last:
            require(last["identity"]==identity and msg["source_clock"]>last["source_clock"],"measurement identity or clock conflict")
        db.execute("INSERT INTO iot_measurements VALUES (?,?,?,?,?,?,?,?)",(*key,msg["source_clock"],identity,fingerprint,utcnow(),encode(msg)))
    return True
