"""Replay five distinct historical measurement streams into the pilot HTTP API.

Reads only the measurement table in completed acceptance databases. Does not
reuse saved model outputs or join distinct assets into one imaginary vehicle.
"""
import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import secrets
import time
from urllib.request import Request, urlopen
from iot.vehicle_pilot import validate, finite

MAPPINGS={
 "bmw":{"voltage_v":"battery_voltage_v","current_a":"battery_current_a",
        "soc_pct":"battery_soc_pct","battery_temp_c":"battery_temp_c"},
 "pronostia":{"horizontal_centered_rms":"research_motor_vibration_rms","rpm":"motor_rpm"},
 "igbt":{"vce_on_median":"research_inverter_vce_v"},
 "thermal_grid":{"temp":"coolant_temp_c"},
 "charging_grid":{"current":"charging_current_a"},
}

def clock(value):
    # Source-local timestamps stay relative; never reinterpret them as UTC.
    if isinstance(value,str):
        t=datetime.fromisoformat(value)
        return (t-datetime(1970,1,1,tzinfo=t.tzinfo)).total_seconds()
    return float(value)

def stream_rows(full,source,run,limit):
    import sqlite3
    file=full/source/"iot.sqlite3"
    if not file.is_file(): raise FileNotFoundError(file)
    with closing(sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        streams=db.execute("""SELECT stream_id,COUNT(*) n FROM iot_measurements
             WHERE run_id=? GROUP BY stream_id ORDER BY n DESC,stream_id LIMIT 20""",(run,)).fetchall()
        for stream,_ in streams:
            rows=db.execute("""SELECT payload FROM iot_measurements
                WHERE run_id=? AND stream_id=? ORDER BY sequence LIMIT ?""",(run,stream,max(limit*6,300)))
            out=[];first=None;last=None
            for (payload,) in rows:
                msg=json.loads(payload)
                if msg["source"]!=source: raise ValueError("Unexpected source")
                vals=msg["measurements"]
                signals={}
                for original,target in MAPPINGS[source].items():
                    v=vals.get(original)
                    if not finite(v): continue
                    # Discard stale grid values; these are conservative demo filters.
                    if source in ("thermal_grid","charging_grid"):
                        age=vals.get(original+"_age_s")
                        if not finite(age) or not 0<=age<=(10 if source=="thermal_grid" else .05): continue
                    signals[target]=v
                if not signals: continue
                t=clock(msg["source_clock"])
                if first is None: first=t
                t-=first
                if last is not None and t<=last: continue
                last=t
                out.append((t,signals))
                if len(out)>=limit: break
            if len(out)>=min(5,limit): return stream,out
    raise ValueError("No usable measurement stream: "+source)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full-dir",type=Path,default=Path("validation-full-v1"))
    p.add_argument("--port",type=int,default=8506)
    p.add_argument("--limit",type=int,default=60)
    p.add_argument("--delay",type=float,default=1)
    args=p.parse_args()
    token=os.environ.get("HEALTHCAR_PILOT_TOKEN")
    if not token: p.error("Set HEALTHCAR_PILOT_TOKEN")
    if not 1<=args.limit<=1000 or args.delay<0: p.error("Invalid replay options")
    report=json.loads((args.full_dir/"acceptance.json").read_text(encoding="utf-8-sig"))
    if report.get("status")!="passed" or report.get("validation_mode")!="full": raise ValueError("Completed full acceptance required")
    suffix=secrets.token_hex(4)
    prepared=[]
    for source in MAPPINGS:
        stream,rows=stream_rows(args.full_dir,source,report["gates"][source]["run_id"],args.limit)
        alias=source+"-replay-"+suffix
        packets=[validate(dict(asset=alias,mode="replay",seq=i,timestamp=t,signals=s))
                 for i,(t,s) in enumerate(rows,1)]
        prepared.append(packets)
        print(f"{alias}: {len(rows)} original measurements from {stream}",flush=True)
    for i in range(max(map(len,prepared))):
        sent=0
        for packets in prepared:
            if i>=len(packets): continue
            req=Request(f"http://127.0.0.1:{args.port}/api/telemetry",
                data=json.dumps(packets[i]).encode(),
                headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
            with urlopen(req,timeout=10) as response: response.read()
            sent+=1
        print(f"Replay step {i+1}: {sent} independent sources",flush=True)
        if i+1<max(map(len,prepared)): time.sleep(args.delay)
    print("Replay complete. Separate historical assets; no synchronized vehicle.",flush=True)

if __name__=="__main__": main()
