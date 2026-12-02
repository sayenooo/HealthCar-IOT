"""Local operator advisory settings, revision history in the pilot database."""
import json
from iot.product_policy import validate_profiles
from iot.vehicle_pilot import CHANNELS, now

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_profile_changes(
        id INTEGER PRIMARY KEY, asset TEXT NOT NULL, mode TEXT NOT NULL,
        channel TEXT NOT NULL, rule TEXT NOT NULL, changed_at REAL NOT NULL)""")

def profiles(db,base):
    merged={key:dict(value) for key,value in base.items()}
    for r in db.execute("SELECT asset,mode,channel,rule FROM pilot_profile_changes ORDER BY id"):
        merged.setdefault((r["asset"],r["mode"]),{})[r["channel"]]=json.loads(r["rule"])
    return merged

def update(db,msg):
    if not isinstance(msg,dict) or set(msg)!={"asset","mode","channel","rule"}:
        raise ValueError("Expected asset, mode, channel and rule")
    asset,mode,channel,rule=(msg[k] for k in ("asset","mode","channel","rule"))
    if not isinstance(channel,str): raise ValueError("Invalid channel")
    validate_profiles({"profiles":[{"asset":asset,"mode":mode,"limits":{channel:rule}}]})
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM pilot_samples WHERE asset=? AND mode=? LIMIT 1",(asset,mode)).fetchone():
            raise ValueError("Unknown telemetry source")
        db.execute("INSERT INTO pilot_profile_changes(asset,mode,channel,rule,changed_at) VALUES (?,?,?,?,?)",
                   (asset,mode,channel,json.dumps(rule,sort_keys=True,allow_nan=False),now()))
    return {"saved":True,"effective":"next measurement for notification lifecycle"}

def catalog():
    return [dict(channel=k,component=c,label=l,unit=u,minimum=lo,maximum=hi,fields=["target_min"] if k=="battery_soc_pct" else ["min","max"])
            for k,(c,l,u,lo,hi) in CHANNELS.items() if not k.startswith("research_")]
