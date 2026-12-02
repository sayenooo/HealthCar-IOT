"""Persistent advisory episodes for normalized telemetry, never research results.

Called inside the same transaction as accepted telemetry. Missing/stale evidence
does not close an episode. One open episode per asset/mode/channel.
"""
import json

ACTIVE={"target_below","warning","forecast_warning"}
CLEAR={"within_target","within_range"}

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_notifications(
        id INTEGER PRIMARY KEY, asset TEXT NOT NULL, mode TEXT NOT NULL,
        channel TEXT NOT NULL, component TEXT NOT NULL, status TEXT NOT NULL,
        opened_seq INTEGER NOT NULL, last_seq INTEGER NOT NULL,
        opened_at REAL NOT NULL, updated_at REAL NOT NULL, closed_at REAL,
        evidence TEXT NOT NULL, opening_evidence TEXT NOT NULL)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS pilot_notification_active
        ON pilot_notifications(asset,mode,channel) WHERE closed_at IS NULL""")

def record(db,msg,profiles,stamp):
    from iot.vehicle_pilot import CHANNELS, trend
    from iot.product_policy import assess
    mode=msg["mode"]
    rules=profiles.get((msg["asset"],mode),{})
    if mode=="replay" or stamp-msg["timestamp"]>30:
        return
    for channel,value in msg["signals"].items():
        rule=rules.get(channel)
        if not rule:
            continue
        component,label,unit,lo,hi=CHANNELS[channel]
        forecast=None
        if channel.endswith("_temp_c"):
            rows=db.execute("""SELECT source_time,signals FROM pilot_samples
                WHERE asset=? AND mode=? ORDER BY seq DESC LIMIT 120""",
                (msg["asset"],mode)).fetchall()
            points=[]
            for row in reversed(rows):
                values=json.loads(row["signals"])
                if channel in values: points.append((row["source_time"],values[channel]))
            forecast=trend(points)
            if forecast and not lo<=forecast["value"]<=hi: forecast=None
        assessment=assess(dict(label=label,unit=unit,value=value,stale=False,forecast=forecast),mode,rule)
        status=assessment["status"]
        evidence=json.dumps(assessment,sort_keys=True,allow_nan=False)
        key=(msg["asset"],mode,channel)
        prior=db.execute("""SELECT id,status FROM pilot_notifications
              WHERE asset=? AND mode=? AND channel=? AND closed_at IS NULL""",key).fetchone()
        if status in ACTIVE:
            if prior:
                db.execute("""UPDATE pilot_notifications SET status=?,last_seq=?,updated_at=?,evidence=?
                    WHERE id=?""",(status,msg["seq"],stamp,evidence,prior["id"]))
            else:
                db.execute("""INSERT INTO pilot_notifications
                    (asset,mode,channel,component,status,opened_seq,last_seq,opened_at,updated_at,evidence,opening_evidence)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)""",(*key,component,status,msg["seq"],msg["seq"],stamp,stamp,evidence,evidence))
        elif prior and status in CLEAR:
            # Lack of a forecast cannot clear a prior forecast warning.
            if prior["status"]=="forecast_warning" and forecast is None: continue
            db.execute("""UPDATE pilot_notifications SET last_seq=?,updated_at=?,closed_at=?,
                evidence=? WHERE id=?""",(msg["seq"],stamp,stamp,evidence,prior["id"]))

def history(db):
    rows=db.execute("""SELECT * FROM pilot_notifications
         ORDER BY (closed_at IS NULL) DESC,updated_at DESC,id DESC LIMIT 200""").fetchall()
    out=[]
    for row in rows:
        item=dict(row)
        item["evidence"]=json.loads(item["evidence"])
        item["opening_evidence"]=json.loads(item["opening_evidence"])
        item["lifecycle"]="open" if item["closed_at"] is None else "resolved"
        out.append(item)
    return out
