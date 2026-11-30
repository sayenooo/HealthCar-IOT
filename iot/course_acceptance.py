"""Bounded archive-backed simultaneous course acceptance, local broker only."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import uuid
from iot.core import require
from iot.course_loop import messages, open_db
from iot.course_approval import requests, decide, dispatch
from iot.validate_inference import verify_prefix_db

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 30

def query(path, sql, params=()):
    db = open_db(path)
    try:
        return db.execute(sql, params).fetchall()
    finally:
        db.close()

def expected_receipts(source, run):
    rows = query(source, "SELECT * FROM iot_inference WHERE run_id=?", (run,))
    expected = {}
    for row in rows:
        for msg in messages(json.loads(row["result_json"]), json.loads(row["decision_json"]),
                            run_id=run, stream_id=row["stream_id"], sequence=row["sequence"]):
            require(msg["message_id"] not in expected, "duplicate expected message")
            expected[msg["message_id"]] = msg
    return expected

def verify_receipts(source, target, run):
    expected = expected_receipts(source, run)
    actual = {r["message_id"]: json.loads(r["body"]) for r in query(
        target, "SELECT message_id,body FROM course_receipts WHERE run_id=? AND stage!='approved_action'", (run,))}
    require(actual == expected, "receiver receipts differ from committed inference")
    counts = dict(Counter(m["stage"] for m in actual.values()))
    require(counts == {"event": LIMIT, "decision": LIMIT, "action": LIMIT, "approval_request": 2},
            "unexpected Paderborn prefix action inventory")
    return counts

def run(archive, work, timeout=180, port=1883, delay=1.0, manual=False):
    require(archive.is_file(), "original Motor archive missing")
    require(timeout > 0 and delay > 0, "positive timeout and replay delay required")
    work.mkdir(parents=True, exist_ok=False)
    source, target = work/"iot.sqlite3", work/"course-receiver.sqlite3"
    run_id = uuid.uuid4().hex
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT/"src"), str(ROOT)]),
               PYTHONUNBUFFERED="1")
    # Isolated local acceptance must not inherit a classroom endpoint configuration.
    for key in list(env):
        if key.startswith("HEALTHCAR_COURSE_MQTT_") or key == "HEALTHCAR_COURSE_ALLOW_SHARED":
            env.pop(key)
    require(not any(k.startswith("HEALTHCAR_COURSE_MQTT_") or
                    k == "HEALTHCAR_COURSE_ALLOW_SHARED" for k in os.environ),
            "clear classroom MQTT environment before local acceptance")
    procs = {}
    started = time.monotonic()
    summary = {"status":"failed", "run_id":run_id, "scope":"30-record historical Paderborn prefix"}
    def start(label, module, *args):
        log = work/(label+".log")
        with log.open("w", encoding="utf-8") as output:
            proc = subprocess.Popen([sys.executable,"-m",module,*map(str,args)],cwd=ROOT,
                                    env=env,stdout=output,stderr=output)
        procs[label] = (proc, log)
        return proc
    def log_text(label):
        return procs[label][1].read_text(encoding="utf-8",errors="replace")
    def check_workers(labels):
        for label in labels:
            require(procs[label][0].poll() is None, label+" exited; inspect log")
    def wait_until(predicate, labels, description):
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline:
            check_workers(labels)
            if predicate():
                return
            time.sleep(.1)
        raise TimeoutError(description)
    def stop(label):
        proc = procs[label][0]
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
    def completed(label):
        proc = procs[label][0]
        require(proc.wait(timeout=timeout)==0, label+" failed; inspect log")
    endpoint = ("--host","127.0.0.1","--port",port)
    model_args = ("--db",source,"--source","paderborn","--archive",archive,
                  "--run-id",run_id,"--source-limit",LIMIT)
    sender_args = ("sender","--db",source,"--run-id",run_id,*endpoint)
    try:
        start("subscriber","iot.subscriber","--db",source,*endpoint)
        wait_until(lambda:"READY:" in log_text("subscriber"),["subscriber"],"subscriber not ready")
        start("inference","iot.inference",*model_args)
        wait_until(lambda:"READY:" in log_text("inference"),["subscriber","inference"],"inference not ready")
        start("receiver","iot.course_loop","receiver","--db",target,"--run-id",run_id,*endpoint)
        wait_until(lambda:"READY:" in log_text("receiver"),["subscriber","inference","receiver"],"receiver not ready")
        start("sender","iot.course_loop",*sender_args)
        active = ["subscriber","inference","receiver","sender"]
        wait_until(lambda:"READY:" in log_text("sender"),active,"sender not ready")
        sensor = start("sensor","iot.sensors","--source","paderborn","--archive",archive,
                       "--run-id",run_id,"--limit",LIMIT,"--delay",delay,
                       "--acceptance-db",source,*endpoint)
        def count(path, table, suffix=""):
            return query(path,"SELECT COUNT(*) FROM "+table+" WHERE run_id=? "+suffix,(run_id,))[0][0]
        # Require a receiver-stored advisory and its sender ACK before replay finishes.
        deadline = time.monotonic()+timeout
        live = False
        while sensor.poll() is None and time.monotonic()<deadline:
            check_workers(active)
            if (count(target,"course_receipts","AND stage='action'")>0 and
                "ACK action " in log_text("sender") and
                count(source,"iot_measurements")<LIMIT and sensor.poll() is None):
                live = True
                break
            time.sleep(.1)
        require(live,"no acknowledged advisory observed before final replay input")
        summary["live_ack_before_replay_end"] = True
        completed("sensor")
        def drained():
            rows = query(source,"SELECT MAX(rowid),COUNT(*) FROM iot_inference WHERE run_id=?",(run_id,))
            cursor = query(source,"SELECT last_rowid FROM course_sender_cursor WHERE run_id=?",(run_id,))
            return rows[0][1]==LIMIT and bool(cursor) and cursor[0][0]==rows[0][0]
        wait_until(drained,active,"course loop did not drain")
        summary["prefix"] = verify_prefix_db(source,run_id,"paderborn",archive,LIMIT)
        require(summary["prefix"]["reference_matches"]==LIMIT and summary["prefix"]["notifications"]==2,
                "prefix references/notifications mismatch")
        summary["receipts"] = verify_receipts(source,target,run_id)
        for label in active:
            require("REJECTED" not in log_text(label), label+" rejected message")
        stop("inference")
        stop("sender")
        start("inference-restart","iot.inference",*model_args,"--once")
        completed("inference-restart")
        output = [x for x in log_text("inference-restart").splitlines() if "new_results=" in x]
        require(len(output)==LIMIT and all(x.endswith("new_results=0") for x in output),"restart parity failed")
        require(verify_prefix_db(source,run_id,"paderborn",archive,LIMIT)==summary["prefix"],"restart reference mismatch")
        summary["inference_restart_parity"] = True
        db = open_db(source)
        try:
            with db:
                db.execute("DELETE FROM course_sender_cursor WHERE run_id=?",(run_id,))
        finally:
            db.close()
        start("sender-retry","iot.course_loop",*sender_args,"--once")
        completed("sender-retry")
        require(verify_receipts(source,target,run_id)==summary["receipts"],"delivery retry changed receipts")
        summary["delivery_retry_parity"] = True
        if manual:
            db = open_db(target)
            try:
                entries = list(requests(db,run_id))
                require(len(entries)==2 and all(x["review"] is None for x in entries),
                        "manual rehearsal requires two untouched requests")
            finally:
                db.close()
            summary.update(status="manual_ready", automated_approval_test=False,
                           manual_operator_browser=False, classroom_contract_verified=False)
            return summary
        # Automated acceptance exercises the same approval API as the UI.
        # These decisions are explicitly test fixtures, not human decisions.
        stop("receiver")
        start("receiver-restart","iot.course_loop","receiver","--db",target,"--run-id",run_id,*endpoint)
        wait_until(lambda:"READY:" in log_text("receiver-restart"),["receiver-restart"],"receiver restart failed")
        db = open_db(target)
        try:
            entries = list(requests(db,run_id))
            require(len(entries)==2 and all(x["review"] is None for x in entries),"unexpected approvals")
            require(dispatch(db,run_id,port=port)==0,"unapproved dispatch")
            for entry,decision in zip(entries,("approve","reject")):
                decide(db,run_id,entry["proposal"]["action_id"],decision,
                       "automated-acceptance-fixture","exercise "+decision+" safety path")
            require(dispatch(db,run_id,port=port)==1,"approved execution missing")
            require(dispatch(db,run_id,port=port)==0,"duplicate execution")
            reviews = [x["review"] for x in requests(db,run_id)]
            require([(x["decision"],x["executed"]) for x in reviews]==[("approve",1),("reject",0)],
                    "approval state mismatch")
            require(count(target,"course_receipts","AND stage='approved_action'")==1,"execution receipt mismatch")
        finally:
            db.close()
        stop("receiver-restart")
        db = open_db(target)
        try:
            require([(x["review"]["decision"],x["review"]["executed"]) for x in requests(db,run_id)]
                    ==[("approve",1),("reject",0)],"approval persistence failed")
        finally:
            db.close()
        summary.update(status="course_prefix_passed", automated_approval_test=True,
                       manual_operator_browser=False, classroom_contract_verified=False)
        return summary
    except BaseException as exc:
        summary["error"] = str(exc)
        raise
    finally:
        for label in reversed(list(procs)):
            stop(label)
        summary["elapsed_seconds"] = round(time.monotonic()-started,3)
        (work/"course-summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--work-dir",type=Path,required=True)
    p.add_argument("--timeout",type=int,default=180)
    p.add_argument("--port",type=int,default=1883)
    p.add_argument("--delay",type=float,default=1.0)
    p.add_argument("--manual",action="store_true",help="Leave approval requests pending for separate human browser rehearsal")
    args=p.parse_args()
    print(json.dumps(run(args.archive.resolve(),args.work_dir.resolve(),args.timeout,args.port,args.delay,args.manual),indent=2))

if __name__=="__main__":
    main()
