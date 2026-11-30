import copy
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from healthcar.component_results import adapt_result
from iot.agent import decide_context
from iot.course_loop import init_receiver, messages, receive, message, topic, open_db
from iot.inference import init, accept
from iot.core import connect, encode, utcnow
from iot.sensors import records

ROOT = Path(__file__).resolve().parents[2]

def fixture():
    r = adapt_result(json.loads((ROOT / "examples/research_replay/battery_01.jsonl").read_text().splitlines()[0]))
    r["status"] = "available"
    r["decision"].update(review=True, notification=True)
    return r

class Stub:
    hash = "course-contract-fixture"
    def step(self, msg):
        return [fixture()]

class CourseDelivery(unittest.TestCase):
    def test_order_dedup_and_high_risk_block(self):
        db = open_db(":memory:")
        try:
            init_receiver(db)
            r = fixture()
            items = list(messages(r, decide_context(r), run_id="demo", stream_id="stream", sequence=1))
            event, decision, action, approval = items
            def put(m):
                return receive(db, "demo", topic("demo", m["stage"]), m)
            with self.assertRaises(ValueError):
                put(action)
            for m in items:
                self.assertEqual(put(m), put(m))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM course_receipts").fetchone()[0], 4)
            forged = message("demo", approval["event_id"], "action", approval["payload"])
            with self.assertRaises(ValueError):
                put(forged)
            tampered = copy.deepcopy(action)
            tampered["payload"]["message"] = "changed"
            with self.assertRaises(ValueError):
                put(tampered)
            with self.assertRaises(ValueError):
                receive(db, "another", topic("another", "action"), action)
        finally:
            db.close()

    @unittest.skipUnless(os.environ.get("HEALTHCAR_MQTT_E2E") == "1", "explicit broker test")
    def test_actual_broker_from_inference_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target, log = [str(Path(tmp) / x) for x in ("source.db", "receiver.db", "receiver.log")]
            run = "course-" + Path(tmp).name.replace("_", "-")
            db = connect(source)
            try:
                init(db)
                row = next(records("bmw"))
                msg = dict(row, run_id=run, published_at=utcnow())
                self.assertEqual(accept(db, msg, Stub(), {(row["stream_id"], 1): encode(row)}), 1)
            finally:
                db.close()
            with open(log, "w") as output:
                proc = subprocess.Popen([sys.executable, "-m", "iot.course_loop", "receiver",
                                         "--db", target, "--run-id", run], stdout=output, stderr=output)
                try:
                    for _ in range(100):
                        if "READY:" in Path(log).read_text():
                            break
                        if proc.poll() is not None:
                            self.fail(Path(log).read_text())
                        time.sleep(.1)
                    else:
                        self.fail("receiver not ready")
                    cmd = [sys.executable, "-m", "iot.course_loop", "sender",
                           "--db", source, "--run-id", run, "--once"]
                    subprocess.run(cmd, check=True, timeout=45)
                    db = sqlite3.connect(source)
                    with db:
                        db.execute("DELETE FROM course_sender_cursor WHERE run_id=?", (run,))
                    db.close()
                    subprocess.run(cmd, check=True, timeout=45)
                    db = sqlite3.connect(target)
                    counts = dict(db.execute("SELECT stage,COUNT(*) FROM course_receipts GROUP BY stage"))
                    db.close()
                    self.assertEqual(counts, {"event": 1, "decision": 1, "action": 1, "approval_request": 1})
                    self.assertNotIn("REJECTED", Path(log).read_text())
                    from iot.course_approval import requests, decide, dispatch
                    db = open_db(target)
                    try:
                        pending = list(requests(db, run))
                        self.assertEqual(len(pending), 1)
                        self.assertIsNone(pending[0]["review"])
                        self.assertEqual(dispatch(db, run), 0)
                        decide(db, run, pending[0]["proposal"]["action_id"],
                               "approve", "test operator", "reviewed fixture evidence")
                        self.assertEqual(dispatch(db, run), 1)
                        self.assertEqual(dispatch(db, run), 0)
                        self.assertEqual(db.execute("SELECT COUNT(*) FROM course_receipts WHERE stage='approved_action'").fetchone()[0], 1)
                        self.assertEqual(list(requests(db, run))[0]["review"]["executed"], 1)
                    finally:
                        db.close()
                    self.assertNotIn("REJECTED", Path(log).read_text())
                finally:
                    proc.terminate()
                    proc.wait(timeout=10)
