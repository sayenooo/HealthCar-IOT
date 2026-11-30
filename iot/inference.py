"""Execute original frozen component runtimes on accepted historical MQTT measurements.

One worker per selected source/run. On restart it rebuilds causal runtime state
from the accepted prefix and verifies previously persisted results.
"""
import argparse
from itertools import islice
import io
import json
import sys
import time
from pathlib import Path
from iot.core import connect, decide, encode, require, utcnow
from iot.measurement_store import init as init_measurements
from iot.agent import decide_context, WINDOW, VERSION
from iot.actions import init as init_actions, record as record_action
from iot.packages import VerifiedArchive
from iot.sensors import records, component_for, inverter_manifest
from iot.grid_sensors import manifest
from iot import session_sensors as sessions

ROOT=Path(__file__).resolve().parents[1]
SUPPORTED=("bmw","nasa","paderborn","pronostia","igbt","thermal_grid","charging_grid","session_risk")
MODE="frozen_model_inference_on_historical_measurements"

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS iot_inference (
        run_id TEXT NOT NULL, stream_id TEXT NOT NULL, sequence INTEGER NOT NULL,
        task TEXT NOT NULL, horizon TEXT NOT NULL, result_json TEXT NOT NULL,
        decision_json TEXT NOT NULL, model_archive_sha256 TEXT NOT NULL,
        computed_at TEXT NOT NULL, PRIMARY KEY(run_id,stream_id,sequence,task,horizon))""")
    db.execute("CREATE INDEX IF NOT EXISTS iot_inference_history ON iot_inference(run_id,stream_id,task,horizon,sequence)")
    init_actions(db)
    db.commit()

class FrozenModels:
    def __init__(self, source, archive):
        require(source in SUPPORTED,"unsupported inference source")
        self.source=source
        self.component=component_for(source)
        self.archive=archive
        self.cache={}
        self.runtimes={}
        sys.path.insert(0,str(ROOT/"components"/self.component/"scripts"))
        self.package=VerifiedArchive(self.component,archive)
        self.hash=self.package.registry["sha256"]

    def __enter__(self):
        self.package.__enter__()
        try:
            if self.component=="battery":
                # The entire ZIP has already matched the immutable repository pin.
                name=self.package.registry["archive_root"]+"/EVIDENCE_SHA256.json"
                self.hashes=json.loads(self.package.zip.read(name))
                if self.source=="nasa":
                    from iot.nasa_soh import prepare
                    self.nasa_params=prepare(self.package,self.hashes)
            elif self.component=="motor":
                self.hashes=json.loads((ROOT/"components/motor/EVIDENCE_SHA256.json").read_text())
            else:
                self.hashes=manifest(self.component)["files_sha256"]
            return self
        except BaseException:
            self.package.__exit__(*sys.exc_info())
            raise

    def __exit__(self,*args):
        self.package.__exit__(*args)

    def load(self,path):
        import joblib
        if path not in self.cache:
            self.cache[path]=joblib.load(io.BytesIO(self.package.read(path,self.hashes[path])))
        return self.cache[path]

    def runtime(self,msg):
        stream=msg["stream_id"]
        if stream in self.runtimes:
            return self.runtimes[stream]
        source=self.source
        ctx=msg.get("context",{})
        if source=="bmw":
            from battery_runtime import BMWVoltageRuntime
            trip=stream.removeprefix("bmw_")
            instance=BMWVoltageRuntime(trip_id=trip,**self.load("results/models/"+trip+".joblib"))
        elif source=="nasa":
            from iot.nasa_soh import NASARuntime
            instance=NASARuntime(stream.removeprefix("nasa_"),self.nasa_params)
        elif source in ("paderborn","pronostia"):
            from motor_runtime import CARDS,PaderbornConditionRuntime,PronostiaForecastRuntime
            bearing=msg["asset_id"].removeprefix(source.upper()+"_")
            index=0 if source=="paderborn" else 1
            fold=next(i for i,roles in enumerate(CARDS[index]["split"],1) if bearing in roles["test"])
            if index==0:
                instance=PaderbornConditionRuntime(bearing_id=bearing,artifact=self.load(f"results/models/A_fold{fold}_fusion.joblib"))
            else:
                instance=PronostiaForecastRuntime(bearing_id=bearing,artifact=self.load(f"results/models/B_fold{fold}.joblib"))
        elif source=="igbt":
            from inverter_runtime import IGBTSessionRuntime
            fold=next(x["fold"] for x in inverter_manifest()["roles"] if x["test"]==ctx["device_id"])
            instance=IGBTSessionRuntime(device_id=ctx["device_id"],session_id=ctx["session_id"],artifact=self.load(f"results/models/inverter_fold{fold}.joblib"))
        elif source=="thermal_grid":
            from thermal_runtime import ThermalSessionRuntime,HORIZONS
            asset=msg["asset_id"]
            instance=ThermalSessionRuntime(asset_id=asset,session_id=ctx["session_id"],bundles={h:self.load(f"results/models/{asset}_h{h}.joblib") for h in HORIZONS})
        elif source==sessions.SOURCE:
            from charging_runtime import ChargingSessionRiskRuntime
            from iot.session_calendar import portable_runtime
            instance=portable_runtime(ChargingSessionRiskRuntime,ctx["post_id"],self.load("results/session_risk/session_risk_model.joblib"))
        else:
            from charging_runtime import ChargingCurrentRuntime
            trial=ctx["trial_id"]
            fold=manifest("charging")["trials"][trial]["fold"]
            instance=ChargingCurrentRuntime(trial,self.load(f"results/monitoring/models/fold{fold}.joblib"))
        self.runtimes[stream]=instance
        return instance

    def step(self,msg):
        source=self.source
        runtime=self.runtime(msg)
        if source==sessions.SOURCE:
            return sessions.apply_event(runtime,msg)
        row=dict(msg["measurements"],asset_id=msg["asset_id"],**msg.get("context",{}))
        clock=msg["source_clock"]
        if source=="bmw":
            row.update(trip_id=msg["stream_id"].removeprefix("bmw_"),window_end_s=clock)
            return [runtime.step(row)]
        if source=="nasa":
            return runtime.step(msg)
        if source in ("paderborn","pronostia"):
            row["bearing_id"]=msg["asset_id"].removeprefix(source.upper()+"_")
            if source=="pronostia":
                row["elapsed_s"]=clock
            return [runtime.step(row)]
        if source=="igbt":
            return list(runtime.step(row).values())
        if source=="thermal_grid":
            row["time"]=clock
            result=runtime.step(row)
            return [result["monitoring"],*result["forecasts"].values()]
        row["time_s"]=clock
        result=runtime.step(row)
        return [result["monitoring"],result["expectation"]]

def index_source(source,archive,limit=None):
    # Compare each received payload to exact verified source rows, not only claimed hashes.
    rows=records(source,archive=archive)
    if limit is not None:
        require(type(limit) is int and limit>0,"invalid source limit")
        rows=islice(rows,limit)
    return {(r["stream_id"],r["sequence"]):encode(r) for r in rows}

def accept(db,msg,models,expected):
    key=(msg["stream_id"],msg["sequence"])
    actual=encode({k:v for k,v in msg.items() if k not in ("run_id","published_at")})
    require(expected.get(key)==actual,"measurement does not match original source row")
    results=models.step(msg)
    if msg["source"]==sessions.SOURCE and msg["context"]["kind"]=="completion":
        require(not results,"completion issued unexpected prediction")
    else:
        require(bool(results),"runtime returned no results")
    run,stream,seq=msg["run_id"],msg["stream_id"],msg["sequence"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        existing=db.execute("SELECT task,horizon,result_json,decision_json,model_archive_sha256 FROM iot_inference WHERE run_id=? AND stream_id=? AND sequence=?",(run,stream,seq)).fetchall()
        prepared=[]
        seen=set()
        for result in results:
            require(result["identity"]["component"]==msg["component"] and result["identity"]["asset_id"]==msg["asset_id"],"result identity mismatch")
            require(result["physical_failure_probability"] is None,"unsupported physical failure claim")
            task=result["task"]
            horizon=encode(result["prediction"]["horizon"])
            require((task,horizon) not in seen,"duplicate runtime result")
            seen.add((task,horizon))
            prior=db.execute("SELECT result_json,decision_json FROM iot_inference WHERE run_id=? AND stream_id=? AND task=? AND horizon=? AND sequence<? ORDER BY sequence DESC LIMIT ?",(run,stream,task,horizon,seq,WINDOW-1)).fetchall()
            previous=json.loads(prior[0]["decision_json"]) if prior else None
            # Preserve existing v1 decisions for exact restart parity; only new records use v2.
            old=next((x for x in existing if x["task"]==task and x["horizon"]==horizon),None)
            if old is not None and "policy_version" not in json.loads(old["decision_json"]):
                action=decide(result,previous)
            else:
                action=decide_context(result,[json.loads(x["result_json"]) for x in reversed(prior)],previous,msg)
            prepared.append((task,horizon,encode(result),encode(action),models.hash))
        if existing:
            require(sorted(map(tuple,existing))==sorted(prepared),"recomputed result differs from persisted result")
            return 0
        for values in prepared:
            stamp=utcnow()
            db.execute("INSERT INTO iot_inference VALUES (?,?,?,?,?,?,?,?,?)",(run,stream,seq,*values,stamp))
            record_action(db,MODE,run,stream,seq,json.loads(values[2]),json.loads(values[3]),stamp,msg)
    return len(prepared)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default="healthcar_iot.sqlite3")
    p.add_argument("--source",choices=SUPPORTED,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--run-id",required=True)
    p.add_argument("--once",action="store_true",help="process current accepted prefix and exit")
    p.add_argument("--source-limit",type=int,help="Restrict verified source index to exact initial prefix")
    args=p.parse_args()
    expected=index_source(args.source,args.archive,args.source_limit)
    db=connect(args.db)
    init_measurements(db)
    init(db)
    cursor=0
    try:
        with FrozenModels(args.source,args.archive) as models:
            print("READY: inference", flush=True)
            while True:
                rows=db.execute("SELECT rowid,payload FROM iot_measurements WHERE run_id=? AND rowid>? ORDER BY rowid LIMIT 256",(args.run_id,cursor)).fetchall()
                for row in rows:
                    msg=json.loads(row["payload"])
                    if msg["source"]==args.source:
                        n=accept(db,msg,models,expected)
                        print(f'{msg["stream_id"]}:{msg["sequence"]} new_results={n}',flush=True)
                    cursor=row["rowid"]
                if not rows:
                    if args.once:
                        break
                    time.sleep(.2)
    finally:
        db.close()

if __name__=="__main__":
    main()
