"""Run all eight archive-backed gates locally, with an explicit acceptance ledger."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from iot.validate_inference import SPECS,REFERENCE_COUNTS
from iot.core import utcnow
from iot.packages import ROOT

SOURCES=("bmw","nasa","paderborn","pronostia","igbt","thermal_grid","charging_grid","session_risk")
PREFIX_LIMITS={"bmw":30,"nasa":30,"paderborn":30,"pronostia":30,"igbt":40,"thermal_grid":300,"charging_grid":100,"session_risk":12000}
DEPENDENCIES=("paho.mqtt.client","numpy","pandas","scipy","sklearn","joblib","pyarrow","thrift","streamlit","matplotlib")

def preflight(directory,host,port):
    registry=json.loads((ROOT/"components/research_packages.json").read_text())["packages"]
    checks={}
    archives={}
    for component,entry in registry.items():
        path=directory/entry["file"]
        try:
            with path.open("rb") as f:
                digest=hashlib.file_digest(f,"sha256").hexdigest()
            ok=digest==entry["sha256"]
            checks["archive:"+component]=dict(passed=ok,sha256=digest)
            if ok:
                archives[component]=path
        except OSError as exc:
            checks["archive:"+component]=dict(passed=False,error=str(exc))
    for module in DEPENDENCIES:
        try:
            importlib.import_module(module)
            checks["dependency:"+module]=dict(passed=True)
        except Exception as exc:
            checks["dependency:"+module]=dict(passed=False,error=str(exc))
    try:
        with socket.create_connection((host,port),timeout=3):
            checks["broker_tcp"]=dict(passed=True)
    except OSError as exc:
        checks["broker_tcp"]=dict(passed=False,error=str(exc))
    return checks,archives

def write(path,ledger):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(ledger,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    temp.replace(path)

def validate_summary(source,summary):
    _,_,inputs,outputs,notifications=SPECS[source]
    return (summary.get("status")=="passed" and summary.get("source")==source
            and summary.get("received")==inputs and summary.get("results")==outputs
            and summary.get("notifications")==notifications and summary.get("reference_matches")==REFERENCE_COUNTS[source]
            and summary.get("restart_parity") is True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages",type=Path,required=True)
    parser.add_argument("--work-dir",type=Path,required=True)
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=1883)
    parser.add_argument("--timeout",type=int,default=7200)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--preflight-only",action="store_true")
    modes.add_argument("--prefix",action="store_true",help="Run bounded original-source gates before full acceptance")
    args=parser.parse_args()
    work=args.work_dir.resolve()
    work.mkdir(parents=True,exist_ok=False)
    report=work/"acceptance.json"
    try:
        revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        dirty=bool(subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=ROOT,text=True).strip())
    except (OSError,subprocess.CalledProcessError):
        revision=None
        dirty=True
    ledger=dict(status="running",started_at=utcnow(),revision=revision,tracked_changes=dirty,
                scope="eight historical measurement feeds; excludes physical vehicle diagnosis",
                validation_mode="prefix" if args.prefix else "full",gates={s:{"status":"pending"} for s in SOURCES})
    write(report,ledger)
    checks,archives=preflight(args.packages.resolve(),args.host,args.port)
    checks["clean_git_revision"]=dict(passed=bool(revision) and not dirty)
    ledger["preflight"]=checks
    if not all(x["passed"] for x in checks.values()):
        ledger.update(status="blocked",finished_at=utcnow())
        write(report,ledger)
        print(json.dumps(ledger,indent=2))
        return 2
    if args.preflight_only:
        ledger.update(status="preflight_passed",finished_at=utcnow())
        write(report,ledger)
        print(json.dumps(ledger,indent=2))
        return 0
    env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(ROOT/"src"),str(ROOT),os.environ.get("PYTHONPATH","")]))
    for source in SOURCES:
        ledger["gates"][source]={"status":"running"}
        write(report,ledger)
        stage=work/source
        component=SPECS[source][0]
        cmd=[sys.executable,"-m","iot.validate_inference","--source",source,
             "--archive",str(archives[component]),"--work-dir",str(stage),
             "--host",args.host,"--port",str(args.port),"--timeout",str(args.timeout)]
        if args.prefix:
            cmd+=["--limit",str(PREFIX_LIMITS[source])]
        with (work/(source+".log")).open("w",encoding="utf-8") as log:
            try:
                result=subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=log,check=False)
                summary=json.loads((stage/"summary.json").read_text()) if result.returncode==0 else {}
                valid=(summary.get("status")=="prefix_passed" and summary.get("source")==source and summary.get("received")==PREFIX_LIMITS[source] and summary.get("reference_matches",0)>0 and summary.get("available",0)>0 and summary.get("restart_parity") is True) if args.prefix else validate_summary(source,summary)
                if result.returncode!=0 or not valid:
                    ledger["gates"][source]={"status":"failed","returncode":result.returncode}
                else:
                    ledger["gates"][source]=summary
            except (OSError,ValueError) as exc:
                ledger["gates"][source]={"status":"failed","error":str(exc)}
        write(report,ledger)
    success="prefix_passed" if args.prefix else "passed"
    ledger.update(status=success if all(g["status"]==success for g in ledger["gates"].values()) else "failed",finished_at=utcnow())
    write(report,ledger)
    print(json.dumps(ledger,indent=2))
    return 0 if ledger["status"]==success else 1

if __name__=="__main__":
    sys.exit(main())
