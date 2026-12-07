"""Local vehicle telemetry pilot, isolated from validated research runs.

Receives normalized measurements from a trusted local gateway. No vehicle
commands, diagnostic-bus access, or claims of a validated physical fault model.
"""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import csv
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import statistics
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
CHANNELS={
 "battery_voltage_v":("battery","Pack voltage","V",0,2000),
 "battery_current_a":("battery","Pack current","A",-3000,3000),
 "battery_soc_pct":("battery","State of charge","%",0,100),
 "battery_soh_pct":("battery","Reported state of health","%",0,100),
 "battery_temp_c":("battery","Battery temperature","°C",-80,200),
 "motor_rpm":("motor","Motor speed","rpm",-100000,100000),
 "motor_temp_c":("motor","Motor temperature","°C",-80,300),
 "motor_vibration_rms_mps2":("motor","Vibration RMS","m/s²",0,100000),
 "inverter_temp_c":("inverter","Inverter temperature","°C",-80,300),
 "inverter_dc_voltage_v":("inverter","DC link voltage","V",0,2000),
 "coolant_temp_c":("thermal","Coolant temperature","°C",-80,200),
 "charging_current_a":("charging","Charging current","A",-3000,3000),
 "charging_power_kw":("charging","Charging power","kW",-2000,2000),
 "research_motor_vibration_rms":("motor","Laboratory vibration RMS","source units",0,1e9),
 "research_inverter_vce_v":("inverter","Laboratory on-state voltage (Vce)","V", -2000,2000),
}
# Broad input plausibility checks only; these are NOT safe operating limits.
COMPONENTS=("battery","motor","inverter","thermal","charging")
ID=re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
MODES={"replay","bench","gateway"}
def now(): return datetime.now(timezone.utc).timestamp()
def connect(path):
    db=sqlite3.connect(path,timeout=10)
    db.row_factory=sqlite3.Row
    return db
def init(db):
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_samples(
        asset TEXT NOT NULL, mode TEXT NOT NULL, seq INTEGER NOT NULL,
        source_time REAL NOT NULL, received_at REAL NOT NULL, signals TEXT NOT NULL,
        PRIMARY KEY(asset,mode,seq))""")
    from iot.product_notifications import init as init_notifications
    init_notifications(db)
    from iot.product_settings import init as init_settings
    init_settings(db)
    db.commit()
def finite(v): return type(v) in (int,float) and math.isfinite(v)
def validate(msg):
    if not isinstance(msg,dict) or set(msg)!={"asset","mode","seq","timestamp","signals"}:
        raise ValueError("Expected asset, mode, seq, timestamp, signals")
    if not isinstance(msg["asset"],str) or not ID.fullmatch(msg["asset"]):
        raise ValueError("Invalid asset alias")
    if not isinstance(msg["mode"],str) or msg["mode"] not in MODES: raise ValueError("Invalid source mode")
    if type(msg["seq"]) is not int or not 1<=msg["seq"]<=2**53-1: raise ValueError("Invalid sequence")
    ts=msg["timestamp"]
    if not finite(ts) or not 0<=ts<=now()+60: raise ValueError("Invalid source timestamp")
    if msg["mode"]!="replay" and ts<946684800: raise ValueError("Gateway and bench timestamps must be UTC Unix seconds")
    signals=msg["signals"]
    if not isinstance(signals,dict) or not signals or not set(signals)<=set(CHANNELS):
        raise ValueError("Unknown or missing signals")
    for k,v in signals.items():
        if k.startswith("research_") and msg["mode"]!="replay": raise ValueError("Research-only channel")
        *_,lo,hi=CHANNELS[k]
        if not finite(v) or not lo<=v<=hi: raise ValueError("Invalid signal: "+k)
    return msg
def ingest(db,msg,profiles=None):
    m=validate(msg)
    key=(m["asset"],m["mode"],m["seq"])
    signals=json.dumps(m["signals"],sort_keys=True,allow_nan=False)
    with db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT source_time,signals FROM pilot_samples WHERE asset=? AND mode=? AND seq=?",key).fetchone()
        if old:
            if old["source_time"]!=m["timestamp"] or old["signals"]!=signals: raise ValueError("Conflicting duplicate")
            return False
        last=db.execute("SELECT seq,source_time FROM pilot_samples WHERE asset=? AND mode=? ORDER BY seq DESC LIMIT 1",key[:2]).fetchone()
        if last and (m["seq"]<=last["seq"] or m["timestamp"]<=last["source_time"]):
            raise ValueError("Out-of-order sample")
        stamp=now()
        db.execute("INSERT INTO pilot_samples VALUES (?,?,?,?,?,?)",(*key,m["timestamp"],stamp,signals))
        if profiles is not None:
            from iot.product_notifications import record
            from iot.product_settings import profiles as effective_profiles
            record(db,m,effective_profiles(db,profiles),stamp)
    return True
def trend(points,horizon=30):
    """Ordinary least-squares trend; experimental, not the frozen ML models."""
    if len(points)<5: return None
    points=points[-30:]
    t0=points[-1][0]
    xs=[t-t0 for t,v in points]; ys=[v for t,v in points]
    span=-xs[0]
    if span<10 or horizon>span or any(b-a>60 for a,b in zip(xs,xs[1:])): return None
    xbar,ybar=statistics.mean(xs),statistics.mean(ys)
    denom=sum((x-xbar)**2 for x in xs)
    if not denom: return None
    slope=sum((x-xbar)*(y-ybar) for x,y in zip(xs,ys))/denom
    pred=ybar+slope*(horizon-xbar)
    if not finite(pred): return None
    return {"value":pred,"horizon_seconds":horizon,"slope_per_second":slope,
            "sample_count":len(points),"method":"local linear trend, not validated for vehicle faults"}
def snapshot(db):
    from iot.product_prediction import evaluate
    assets=[]
    for key in db.execute("SELECT asset,mode,COUNT(*) AS n,MAX(received_at) AS stamp FROM pilot_samples GROUP BY asset,mode ORDER BY stamp DESC").fetchall():
        rows=db.execute("SELECT * FROM pilot_samples WHERE asset=? AND mode=? ORDER BY seq DESC LIMIT 120",(key["asset"],key["mode"])).fetchall()
        series=defaultdict(list)
        for row in reversed(rows):
            for name,value in json.loads(row["signals"]).items():
                series[name].append((row["source_time"],value,row["received_at"]))
        items=[]
        for name,(component,label,unit,lo,hi) in CHANNELS.items():
            pts=series[name]
            if not pts: continue
            t,v,received=pts[-1]
            stale=now()-received>30 or (key["mode"]!="replay" and now()-t>30)
            # Do not predict SOC/SOH, charging status or rapid operating changes
            # as if a time trend established component health.
            model=trend([(x,y) for x,y,_ in pts]) if (not stale or key["mode"]=="replay") and name.endswith("_temp_c") else None
            if model and not lo<=model["value"]<=hi: model=None
            items.append({"component":component,"channel":name,"label":label,"unit":unit,
               "value":v,"source_time":t,"age_seconds":max(0,now()-received),
               "stale":stale,"forecast":model,"history":[[x,y] for x,y,_ in pts[-60:]],
               "ml_shadow":evaluate([(x,y) for x,y,_ in pts],lo,hi,stale=stale,mode=key["mode"])})
        assets.append({"asset":key["asset"],"mode":key["mode"],"count":key["n"],
          "receiving":now()-key["stamp"]<=30,"signals":items})
    return {"assets":assets,"server_time":now(),"model_status":"Pilot temperature trend only; no validated vehicle fault models"}
def replay(args):
    path=ROOT/"components/battery/data/processed/bmw_battery_10s.csv"
    mapping={"voltage_v":"battery_voltage_v","current_a":"battery_current_a","soc_pct":"battery_soc_pct","battery_temp_c":"battery_temp_c"}
    if not args.token: raise ValueError("Set HEALTHCAR_PILOT_TOKEN")
    alias=args.asset or "bmw-replay-"+secrets.token_hex(4)
    seq=0; previous=None; trip=None
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            if trip is None: trip=row["trip_id"]
            if row["trip_id"]!=trip: continue
            t=float(row["window_end_s"])
            if previous is not None and t<=previous: continue
            previous=t; seq+=1
            msg={"asset":alias,"mode":"replay","seq":seq,"timestamp":t,
                 "signals":{dst:float(row[src]) for src,dst in mapping.items()}}
            req=Request("http://127.0.0.1:"+str(args.port)+"/api/telemetry",
                data=json.dumps(msg).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+args.token},method="POST")
            with urlopen(req,timeout=10) as response: response.read()
            print(f"{alias} · sample {seq}",flush=True)
            if seq>=args.limit: break
            time.sleep(args.delay)
    print(f"Replay complete: {seq} samples. Source timestamps remain historical elapsed seconds.",flush=True)
def serve(args):
    if not args.token or len(args.token)<24: raise ValueError("Set HEALTHCAR_PILOT_TOKEN to at least 24 characters")
    path=Path(args.db)
    gateway_only=getattr(args,"gateway_only",False)
    # Refuse to point this pilot at an existing research database.
    if path.exists():
        with closing(connect(path)) as db:
            names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if names-{"pilot_samples","pilot_notifications","pilot_profile_changes"}: raise ValueError("Choose an isolated pilot database")
            if gateway_only and "pilot_samples" in names and db.execute("SELECT 1 FROM pilot_samples WHERE mode!='gateway' LIMIT 1").fetchone():
                raise ValueError("Gateway-only mode requires a separate database without synthetic or replay samples")
    with closing(connect(path)) as db: init(db)
    from iot.product_policy import load_profiles, enrich
    profiles=load_profiles(getattr(args,"profiles",None))
    from iot.product_research_view import research_state
    from iot.product_notifications import history
    from iot.product_settings import profiles as effective_profiles, update, catalog
    operator=os.environ.get("HEALTHCAR_OPERATOR_TOKEN","")
    if operator and (len(operator)<24 or operator==args.token): raise ValueError("Use a distinct operator token of at least 24 characters")
    review_token=os.environ.get("HEALTHCAR_DEFENSE_REVIEW_TOKEN","")
    if review_token and (gateway_only or not getattr(args,"research_dir",None) or len(review_token)<24 or review_token in (operator,args.token)):
        raise ValueError("Invalid isolated defense review configuration")
    review_port=int(os.environ.get("HEALTHCAR_DEFENSE_BROKER_PORT","1883")) if review_token else 1883
    if not 1<=review_port<=65535: raise ValueError("Invalid review broker port")
    html=Path(__file__).with_name("vehicle_pilot.html").read_bytes()
    driver_html=Path(__file__).with_name("driver_dashboard.html").read_bytes()
    from iot.v3.assets import FILES as cockpit_assets, read_asset
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,kind="application/json"):
            body=data if isinstance(data,bytes) else json.dumps(data,allow_nan=False).encode()
            self.send_response(status);self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(body)
        def local_host(self):
            return self.headers.get("Host") in {f"127.0.0.1:{args.port}",f"localhost:{args.port}"}
        def do_GET(self):
            if not self.local_host(): self.reply(403,{"error":"Local host only"});return
            p=urlsplit(self.path).path
            if p=="/": self.reply(200,driver_html,"text/html; charset=utf-8")
            elif p=="/service": self.reply(200,html,"text/html; charset=utf-8")
            elif p=="/v3":
                self.send_response(308); self.send_header("Location","/v3/"); self.end_headers()
            elif p in cockpit_assets:
                try:
                    body, kind = read_asset(p)
                except OSError:
                    self.reply(503, {"error": "Cockpit asset unavailable"})
                else:
                    self.reply(200, body, kind)
            elif p=="/api/state":
                with closing(connect(path)) as db:
                    db.execute("BEGIN")
                    rules=effective_profiles(db,profiles)
                    state=enrich(snapshot(db),rules)
                    for asset in state["assets"]: asset["limits"]=rules.get((asset["asset"],asset["mode"]),{})
                    state["settings_catalog"]=catalog()
                    state["settings_enabled"]=bool(operator)
                    state["gateway_only"]=gateway_only
                    self.reply(200,state)
            elif p=="/api/notifications":
                with closing(connect(path)) as db: self.reply(200,{"notifications":history(db)})
            elif p=="/api/research": self.reply(200,research_state(getattr(args,"research_dir",None)))
            else: self.reply(404,{"error":"Not found"})
        def do_POST(self):
            if not self.local_host(): self.reply(403,{"error":"Local host only"});return
            endpoint=urlsplit(self.path).path
            if endpoint == "/api/course/review":
                if not review_token or self.headers.get("Origin") not in (f"http://127.0.0.1:{args.port}",f"http://localhost:{args.port}"):
                    self.reply(403,{"error":"Local manual review unavailable"});return
                if not hmac.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+review_token).encode()):
                    self.reply(401,{"error":"Unauthorized"});return
                try:
                    size=int(self.headers.get("Content-Length","0"))
                    if not 0<size<=8192: raise ValueError("Invalid body size")
                    from iot.defense_review import operate
                    result=operate(args.research_dir,json.loads(self.rfile.read(size)),review_port)
                    self.reply(200,result)
                except (ValueError,TypeError,OverflowError,KeyError) as e: self.reply(400,{"error":str(e)})
                except (OSError,RuntimeError,sqlite3.Error): self.reply(503,{"error":"Review operation failed; refresh evidence before retry"})
                return
            if endpoint not in ("/api/telemetry","/api/settings"): self.reply(404,{"error":"Not found"});return
            token=operator if endpoint=="/api/settings" else args.token
            if endpoint=="/api/settings" and (not operator or self.headers.get("Origin") not in (None,f"http://127.0.0.1:{args.port}",f"http://localhost:{args.port}")):
                self.reply(403,{"error":"Local operator settings unavailable"});return
            if not hmac.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+token).encode()):
                self.reply(401,{"error":"Unauthorized"});return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=8192: raise ValueError("Invalid body size")
                m=json.loads(self.rfile.read(size))
                if gateway_only and (not isinstance(m,dict) or m.get("mode")!="gateway"):
                    raise ValueError("Gateway-only server accepts gateway sources only")
                with closing(connect(path)) as db:
                    result=update(db,m) if endpoint=="/api/settings" else {"stored":ingest(db,m,profiles)}
                self.reply(200,result)
            except (ValueError,TypeError,OverflowError) as e: self.reply(400,{"error":str(e)})
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        url=f"http://127.0.0.1:{args.port}/"
        print(f"HealthCar vehicle pilot: {url}",flush=True)
        if on_ready := getattr(args,"on_ready",None):
            on_ready()
        if getattr(args,"open_browser",False):
            import webbrowser
            try:
                if not webbrowser.open(url): print("Open the URL above in your browser.",flush=True)
            except (OSError,webbrowser.Error):
                print("Open the URL above in your browser.",flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("serve","replay"))
    p.add_argument("--db",default="healthcar-pilot.sqlite3")
    p.add_argument("--port",type=int,default=8506)
    p.add_argument("--asset")
    p.add_argument("--gateway-only",action="store_true",help="Serve only external gateway inputs in a separate persistent database")
    p.add_argument("--research-dir",type=Path,help="Dedicated fresh product research run directory")
    p.add_argument("--profiles",type=Path,help="Explicit per-asset advisory profile JSON")
    p.add_argument("--limit",type=int,default=60)
    p.add_argument("--delay",type=float,default=.75)
    p.add_argument("--token",default=os.environ.get("HEALTHCAR_PILOT_TOKEN"))
    a=p.parse_args()
    if a.limit<1 or a.delay<0: p.error("Invalid replay limit/delay")
    (serve if a.command=="serve" else replay)(a)
if __name__=="__main__": main()
