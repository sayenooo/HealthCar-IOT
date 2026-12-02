"""Run bounded original-model product demonstrations in isolated processes.

Not a reference comparison or vehicle validation. Every child verifies its
pinned archive and complete source envelopes using the original research code.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PLAN=(("bmw","battery",30),("nasa","battery",30),
      ("paderborn","motor",30),("pronostia","motor",30),
      ("igbt","inverter",40),("thermal_grid","thermal",300),
      ("charging_grid","charging",100),("session_risk","charging",300))

def write_status(root,source,status,**extra):
    path=root/(source+".json")
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(source=source,status=status,**extra)),encoding="utf-8")
    tmp.replace(path)

def run(packages,root):
    registry=json.loads((ROOT/"components/research_packages.json").read_text())["packages"]
    root.mkdir(parents=True,exist_ok=False)
    for source,component,limit in PLAN:
        write_status(root,source,"pending",limit=limit)
    failed=[]
    for source,component,limit in PLAN:
        archive=packages/registry[component]["file"]
        write_status(root,source,"running",limit=limit)
        log=root/(source+".log")
        try:
            with log.open("w",encoding="utf-8") as out:
                result=subprocess.run([sys.executable,"-m","iot.product_research",
                    "--source",source,"--archive",str(archive),"--work-dir",str(root),
                    "--limit",str(limit),"--delay","0.15"],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,timeout=1800)
            if result.returncode or not (root/source/"complete.json").is_file():
                raise RuntimeError("Worker did not complete; see "+log.name)
            write_status(root,source,"computed",limit=limit)
            print(source+": computed (not acceptance)",flush=True)
        except (OSError,RuntimeError,subprocess.TimeoutExpired) as exc:
            failed.append(source)
            write_status(root,source,"failed",limit=limit,error=str(exc))
            print(source+": failed; inspect "+str(log),flush=True)
    print("Product research demo: "+str(len(PLAN)-len(failed))+"/"+str(len(PLAN))+" workers completed.",flush=True)
    return int(bool(failed))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packages",type=Path,required=True)
    p.add_argument("--work-dir",type=Path,required=True)
    a=p.parse_args()
    sys.exit(run(a.packages.resolve(),a.work_dir.resolve()))

if __name__=="__main__":
    main()
