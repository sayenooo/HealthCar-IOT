"""Guard tests for the explicitly enabled local review adapter."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from iot.defense_review import operate, manual_context


class DefenseReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.work = self.root / "paderborn"
        self.work.mkdir()
        self.target = self.work / "course-receiver.sqlite3"
        with sqlite3.connect(self.target) as db:
            db.execute("CREATE TABLE fixture (id INTEGER)")
        db.close()
        self.summary = {
            "status": "manual_ready", "run_id": "fixture",
            "automated_approval_test": False, "live_ack_before_replay_end": True,
            "inference_restart_parity": True, "delivery_retry_parity": True}
        self.write()

    def write(self):
        (self.root / "paderborn.json").write_text(json.dumps(
            {"kind": "course_mqtt", "status": "manual_ready"}))
        (self.work / "course-summary.json").write_text(json.dumps(self.summary))

    def test_reject_unready_and_wrong_run(self):
        self.assertEqual(manual_context(self.root), (self.target, "fixture"))
        with patch("iot.defense_review.dispatch") as dispatch:
            with self.assertRaises(ValueError):
                operate(self.root, {"operation": "dispatch", "run_id": "wrong"}, 1883)
            self.summary["automated_approval_test"] = True
            self.write()
            with self.assertRaises(ValueError):
                operate(self.root, {"operation": "dispatch", "run_id": "fixture"}, 1883)
            dispatch.assert_not_called()

    def test_delegate_to_existing_approval_and_dispatch(self):
        body = {"operation": "review", "run_id": "fixture", "action_id": "id",
                "decision": "reject", "operator": "student", "reason": "insufficient"}
        with patch("iot.defense_review.decide") as decide:
            self.assertEqual(operate(self.root, body, 1883), {"recorded": True})
            self.assertEqual(decide.call_args.args[1:], ("fixture", "id", "reject", "student", "insufficient"))
        with patch("iot.defense_review.dispatch", return_value=1) as dispatch:
            self.assertEqual(operate(self.root, {"operation": "dispatch", "run_id": "fixture"}, 1884),
                             {"acknowledged": 1})
            self.assertEqual(dispatch.call_args.kwargs, {"host": "127.0.0.1", "port": 1884})


    def test_real_receiver_database_rejects_override_and_unapproved_execution(self):
        from contextlib import closing
        from iot.course_loop import open_db, init_receiver, receive, messages, message, topic
        from iot.course_approval import requests, execution_payload
        from iot.agent import decide_context
        from test_course_loop import fixture
        run = "fixture"
        with closing(open_db(self.target)) as db:
            init_receiver(db)
            result = fixture()
            for seq in (1, 2):
                for msg in messages(result, decide_context(result), run_id=run,
                                    stream_id="s", sequence=seq):
                    receive(db, run, topic(run, msg["stage"]), msg)
            entries = list(requests(db, run))
        self.assertEqual(len(entries), 2)
        for entry, decision in zip(entries, ("approve", "reject")):
            payload = {"operation": "review", "run_id": run,
                       "action_id": entry["proposal"]["action_id"], "decision": decision,
                       "operator": "student", "reason": "reviewed test evidence"}
            self.assertEqual(operate(self.root, payload, 1883), {"recorded": True})
            with self.assertRaises(ValueError):
                operate(self.root, payload, 1883)
        with closing(open_db(self.target)) as db:
            approved, rejected = list(requests(db, run))
            def execute(entry):
                msg = message(run, entry["event_id"], "approved_action",
                              execution_payload(entry["review"]))
                return receive(db, run, topic(run, "approved_action"), msg)
            with self.assertRaises(ValueError):
                execute(rejected)
            self.assertEqual(execute(approved), execute(approved))
            self.assertEqual([r["review"]["executed"] for r in requests(db, run)], [1, 0])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM course_receipts WHERE stage='approved_action'").fetchone()[0], 1)
        self.assertEqual(operate(self.root, {"operation": "dispatch", "run_id": run}, 1883),
                         {"acknowledged": 0})

if __name__ == "__main__":
    unittest.main()
