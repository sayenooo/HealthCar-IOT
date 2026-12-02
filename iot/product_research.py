"""Fresh source-specific research inference for the product's separate research panel.

Uses complete original measurement envelopes, pinned model archives and the existing
contextual agent. Does not send laboratory features through the vehicle gateway.
"""
import argparse
import json
from pathlib import Path
import time
import uuid
from iot.core import connect, utcnow
from iot.inference import FrozenModels, SUPPORTED, accept, index_source, init
from iot.measurement_store import ingest_measurement, init as init_measurements
from iot.sensors import TOPIC_PREFIX

def run(source,archive,root,limit,delay):
    work=root/source
    work.mkdir(parents=True,exist_ok=False)
    run_id=uuid.uuid4().hex
    db=connect(work/"iot.sqlite3")
    try:
        init_measurements(db)
        init(db)
        expected=index_source(source,archive,limit)
        if len(expected)!=limit:
            raise ValueError("Source prefix too short or duplicate source identities")
        total=0
        with FrozenModels(source,archive) as models:
            for i,raw in enumerate(expected.values(),1):
                msg=dict(json.loads(raw),run_id=run_id,published_at=utcnow())
                ingest_measurement(db,msg,TOPIC_PREFIX+msg["component"])
                n=accept(db,msg,models,expected)
                total+=n
                print(f"{source} {i}/{limit}: {n} newly calculated results",flush=True)
                if delay: time.sleep(delay)
        if total==0:
            raise ValueError("No inference outputs in this prefix")
        (work/"complete.json").write_text(json.dumps(dict(run_id=run_id,received=limit,results=total,status="computed",scope="historical research; not vehicle inference")),encoding="utf-8")
    finally:
        db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=SUPPORTED,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--work-dir",type=Path,required=True)
    p.add_argument("--limit",type=int,default=30)
    p.add_argument("--delay",type=float,default=.5)
    a=p.parse_args()
    if not 1<=a.limit<=12000 or not 0<=a.delay<=60: p.error("Invalid bounded run")
    run(a.source,a.archive.resolve(),a.work_dir.resolve(),a.limit,a.delay)

if __name__=="__main__":
    main()
