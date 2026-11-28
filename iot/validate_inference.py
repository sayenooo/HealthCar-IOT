"""Archive-backed IoT inference acceptance gate for eight source feeds.

Run the actual sensor publisher through Mosquitto and the actual subscriber,
then execute the inference worker twice to verify restart parity. NASA reconstructs original fitting folds once; other feeds use frozen artifacts.
no saved estimates used as input, and no fabricated PASS on missing archives.
"""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from iot.core import connect,require
from iot.inference import FrozenModels, MODE
from iot.sensors import records
from itertools import islice
from healthcar.component_results import adapt_result

ROOT=Path(__file__).resolve().parents[1]
SPECS={
    "bmw":("battery","results/healthcar_battery_events.jsonl",555,555,6),
    "nasa":("battery","results/healthcar_battery_events.jsonl",636,1908,0),
    "igbt":("inverter","results/models/inverter_events.jsonl",622,1244,16),
    "paderborn":("motor","results/models/motor_events.jsonl",952,952,80),
    "pronostia":("motor","results/models/motor_events.jsonl",7532,7532,0),
    "thermal_grid":("thermal","results/healthcar_common_results.jsonl",90579,362316,206),
    "charging_grid":("charging","results/monitoring/healthcar_charging_results.jsonl",202244,404488,235),
    "session_risk":("charging","results/session_risk/healthcar_session_risk_results.jsonl",596913,155841,14785),
}

def compare(actual,reference,path="result"):
    if isinstance(reference,dict):
        require(isinstance(actual,dict) and set(actual)==set(reference),path+": fields differ")
        for key in reference:
            compare(actual[key],reference[key],path+"."+key)
    elif type(reference) in (int,float):
        require(type(actual) in (int,float) and math.isclose(actual,reference,rel_tol=0,abs_tol=1e-9),path+": numeric mismatch")
    else:
        require(type(actual) is type(reference) and actual==reference,path+": value mismatch")

# These counts are pinned in the original 2026-11-13 full component reports.
REFERENCE_COUNTS={"bmw":555,"nasa":1848,"igbt":1244,"paderborn":952,"pronostia":7497,"thermal_grid":169208,"charging_grid":401693,"session_risk":155841}
AVAILABILITY={"session_risk":(155841,0,0),"nasa":(1848,60,0),"pronostia":(7497,35,0),"thermal_grid":(214891,147425,45683),"charging_grid":(401693,2795,0)}

def result_key(r,source=None):
    clock=r["timing"]["as_of"]
    if source=="charging_grid" and isinstance(clock,(float,int)):
        clock=round(clock,9)
    return (r["identity"]["asset_id"],r["identity"]["source_id"],r["task"],clock,r["prediction"]["horizon"])

def reference_selected(source,item):
    if source=="bmw":
        return item["task"]=="voltage_monitoring"
    if source=="nasa":
        return item["task"]=="lab_soh_forecast"
    if source=="paderborn":
        return item["task"]=="bearing_condition_monitoring"
    if source=="pronostia":
        return item["task"]=="future_vibration_indicator"
    if source in ("thermal_grid","charging_grid"):
        return item["estimate"] is not None
    return True

def check_unmatched(source,r):
    """No reference is not automatically a pass."""
    if source=="nasa":
        require(r["status"]=="unavailable" and r["task"]=="lab_soh_forecast" and r["unavailable_reason"]=="warmup","unexpected NASA result")
    elif source=="pronostia":
        require(r["status"]=="unavailable" and r["task"]=="future_vibration_indicator" and r["unavailable_reason"]=="insufficient_valid_history","unexpected Motor result")
    elif source=="thermal_grid":
        require(r["status"]=="unavailable" or (r["status"]=="available" and r["task"]=="coolant_inlet_temperature_forecast"),"unexpected Thermal monitoring result")
    elif source=="charging_grid":
        require(r["status"]=="unavailable","unexpected available Charging result")
    else:
        require(False,"unrecognized runtime result")

def references(source,archive,keys=None):
    _,path,*_=SPECS[source]
    result={}
    with FrozenModels(source,archive) as models:
        raw=models.package.read(path,models.hashes[path])
    for line in raw.splitlines():
        item=json.loads(line)
        if not reference_selected(source,item):
            continue
        # Avoid normalizing and retaining hundreds of thousands of unrelated\n        # reference records during a short prefix gate.\n        if keys is not None:\n            clock=item["as_of"]\n            if source=="charging_grid" and isinstance(clock,(int,float)):\n                clock=round(clock,9)\n            if (item["asset_id"],item["source_id"],item["task"],clock,item["horizon"]) not in keys:\n                continue\n        r=adapt_result(item)
        key=result_key(r,source)
        require(key not in result,"duplicate reference")
        result[key]=r
    return result

def verify_db(db_path,run_id,source,archive):
    component,_,inputs,outputs,notifications=SPECS[source]
    refs=references(source,archive)
    db=connect(db_path)
    counts=Counter()
    try:
        received=db.execute("SELECT COUNT(*) FROM iot_measurements WHERE run_id=?",(run_id,)).fetchone()[0]
        require(received==inputs,"incomplete measurement delivery")
        if source=="session_risk":
            kinds=dict(db.execute("SELECT json_extract(payload,\'$.context.kind\'),COUNT(*) FROM iot_measurements WHERE run_id=? GROUP BY 1",(run_id,)).fetchall())
            require(kinds=={"start":155841,"completion":441072},"session event coverage differs")
        rows=db.execute("SELECT * FROM iot_inference WHERE run_id=?",(run_id,)).fetchall()
        require(len(rows)==outputs and len(refs)==REFERENCE_COUNTS[source],"incomplete inference/reference coverage")
        for row in rows:
            result=json.loads(row["result_json"])
            decision=json.loads(row["decision_json"])
            key=result_key(result,source)
            if key in refs:
                compare(result,refs.pop(key))
                counts["reference_matches"]+=1
            else:
                check_unmatched(source,result)
                if result["status"]=="available":
                    counts["additional_causal_forecasts"]+=1
            require(result["identity"]["component"]==component,"component mismatch")
            require(decision["informational_only"] is True,"invalid advisory mode")
            if result["decision"]["notification"]:
                require(decision["action"]=="early_warning","agent missed original notification")
                counts["notifications"]+=1
            counts["available" if result["status"]=="available" else "unavailable"]+=1
        require(not refs and counts["notifications"]==notifications,"unmatched reference or notification")
        lifecycle=db.execute("SELECT COUNT(*) FROM iot_advisory_log WHERE mode=? AND run_id=? AND transition='model_notification'",("frozen_model_inference_on_historical_measurements",run_id)).fetchone()[0]
        require(lifecycle==notifications,"advisory lifecycle missed or duplicated model notification")
        require(db.execute("""SELECT COUNT(*) FROM iot_inference i LEFT JOIN iot_measurements m
                  ON i.run_id=m.run_id AND i.stream_id=m.stream_id AND i.sequence=m.sequence
                  WHERE i.run_id=? AND m.sequence IS NULL""",(run_id,)).fetchone()[0]==0,"orphan inference record")
        require(counts["reference_matches"]==REFERENCE_COUNTS[source],"incomplete reference matching")
        if source in AVAILABILITY:
            require(tuple(counts[k] for k in ("available","unavailable","additional_causal_forecasts"))==AVAILABILITY[source],"runtime availability inventory differs")
        return dict(source=source,received=received,results=len(rows),available=counts["available"],unavailable=counts["unavailable"],notifications=counts["notifications"],reference_matches=counts["reference_matches"],additional_causal_forecasts=counts["additional_causal_forecasts"],numeric_atol=1e-9)
    finally:
        db.close()

def verify_prefix_db(db_path,run_id,source,archive,limit):
    """Check a real causal prefix, never promote it to a complete source PASS."""
    from iot.core import encode
    expected=list(islice(records(source,archive=archive),limit))
    require(len(expected)==limit,"source prefix too short")
    db=connect(db_path)
    try:
        rows=db.execute("SELECT payload FROM iot_measurements WHERE run_id=? ORDER BY rowid",(run_id,)).fetchall()
        require(len(rows)==limit,"incomplete prefix delivery")
        for row,ref in zip(rows,expected):
            message=json.loads(row["payload"])
            require(encode({k:v for k,v in message.items() if k not in ("run_id","published_at")})==encode(ref),"prefix source mismatch")
        per_input={"bmw":1,"nasa":3,"igbt":2,"paderborn":1,"pronostia":1,"thermal_grid":4,"charging_grid":2}
        output_count=sum(int(x["context"]["kind"]=="start") for x in expected) if source=="session_risk" else limit*per_input[source]
        require(output_count>0,"prefix contains no prediction-producing inputs; increase limit")
        rows=db.execute("SELECT * FROM iot_inference WHERE run_id=?",(run_id,)).fetchall()
        require(len(rows)==output_count,"prefix result coverage mismatch")
        # Only compare references keyed to actual source inputs; for forecasts
        # without an archived evaluation target use the explicit unmatched policy.
        keys={result_key(json.loads(row["result_json"]),source) for row in rows}
        refs=references(source,archive,keys)
        counts=Counter()
        seen=set()
        for row in rows:
            result=json.loads(row["result_json"])
            decision=json.loads(row["decision_json"])
            key=result_key(result,source)
            require(key not in seen,"duplicate prefix result key")
            seen.add(key)
            if key in refs:
                compare(result,refs[key])
                counts["matches"]+=1
            else:
                check_unmatched(source,result)
                counts["additional"]+=int(result["status"]=="available")
            require(decision["informational_only"] is True and result["physical_failure_probability"] is None,"invalid research scope")
            if result["decision"]["notification"]:
                require(decision["action"]=="early_warning","missing warning")
                counts["notifications"]+=1
            counts[result["status"]]+=1
        require(counts["available"]>0 and counts["matches"]>0,"prefix has no comparable available inference; increase limit")
        notifications=db.execute("SELECT COUNT(*) FROM iot_advisory_log WHERE mode=? AND run_id=? AND transition='model_notification'",(MODE,run_id)).fetchone()[0]
        require(notifications==counts["notifications"],"prefix notification mismatch")
        return dict(source=source,received=limit,results=output_count,available=counts["available"],unavailable=counts["unavailable"],notifications=counts["notifications"],reference_matches=counts["matches"],additional_causal_forecasts=counts["additional"],numeric_atol=1e-9)
    finally:
        db.close()

def run(source,archive,host,port,work,timeout=7200,limit=None):
    require(limit is None or 0<limit<SPECS[source][2],"prefix limit must be positive and smaller than full source")
    target=limit if limit is not None else SPECS[source][2]
    work.mkdir(parents=True,exist_ok=False)
    db=work/"iot.sqlite3"
    log=work/"subscriber.log"
    def command(module,*args):
        return [sys.executable,"-m",module,*map(str,args)]
    env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(ROOT/"src"),str(ROOT),os.environ.get("PYTHONPATH","")]))
    def invoke(module,*args):
        # Keep stderr and stdout even if subprocess exits or times out.
        # The outer acceptance ledger must point to diagnostic logs.
        label=module.rsplit(".",1)[-1]
        if label=="inference" and (work/"inference.stdout.log").exists():
            label="inference-restart"
        out_path=work/(label+".stdout.log")
        err_path=work/(label+".stderr.log")
        with out_path.open("w",encoding="utf-8") as out, err_path.open("w",encoding="utf-8") as err:
            try:
                subprocess.run(command(module,*args),cwd=ROOT,env=env,check=True,stdout=out,stderr=err,timeout=timeout)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
                raise RuntimeError(f"{module} failed; inspect {out_path} and {err_path}") from exc
        return out_path.read_text(encoding="utf-8",errors="replace")
    with log.open("w",encoding="utf-8") as out:
        worker=subprocess.Popen(command("iot.subscriber","--db",db,"--host",host,"--port",port),cwd=ROOT,env=env,stdout=out,stderr=out)
        try:
            for _ in range(150):
                if "READY:" in log.read_text(encoding="utf-8"):
                    break
                require(worker.poll() is None,"subscriber exited")
                time.sleep(.1)
            else:
                raise RuntimeError("subscriber not ready")
            prefix_args=("--limit",limit) if limit is not None else ()
            stdout=invoke("iot.sensors","--source",source,"--archive",archive,"--host",host,"--port",port,"--delay",0,*prefix_args)
            run_id=re.search(r"run_id=([a-f0-9]+)",stdout)
            require(run_id is not None,"missing run id")
            run_id=run_id.group(1)
            for _ in range(200):
                con=connect(db)
                try:
                    n=con.execute("SELECT COUNT(*) FROM iot_measurements WHERE run_id=?",(run_id,)).fetchone()[0]
                finally:
                    con.close()
                if n==target:
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("incomplete MQTT delivery")
            require("REJECTED" not in log.read_text(encoding="utf-8"),"subscriber rejected a message")
            args=("--db",db,"--source",source,"--archive",archive,"--run-id",run_id,"--once")
            if limit is not None:
                args+=("--source-limit",limit)
            def verify():
                return verify_db(db,run_id,source,archive) if limit is None else verify_prefix_db(db,run_id,source,archive,limit)
            (work/"inference.log").write_text(invoke("iot.inference",*args),encoding="utf-8")
            result=verify()
            restart=invoke("iot.inference",*args)
            require(all(x.endswith("new_results=0") for x in restart.splitlines() if "new_results=" in x) and restart.count("new_results=")==target,"restart parity incomplete")
            verify()
            result.update(status="passed" if limit is None else "prefix_passed",run_id=run_id,restart_parity=True,scope="historical source-specific research inference")
            (work/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
            return result
        finally:
            worker.terminate()
            worker.wait(timeout=15)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=SPECS,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--work-dir",type=Path,required=True)
    p.add_argument("--host",default="127.0.0.1")
    p.add_argument("--port",type=int,default=1883)
    p.add_argument("--timeout",type=int,default=7200,help="Per subprocess timeout in seconds")
    p.add_argument("--limit",type=int,help="Validate an exact initial source prefix; never counts as full PASS")
    args=p.parse_args()
    print(json.dumps(run(args.source,args.archive.resolve(),args.host,args.port,args.work_dir.resolve(),args.timeout,args.limit),indent=2))

if __name__=="__main__":
    main()
