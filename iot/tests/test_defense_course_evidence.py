"""Read-only course evidence projection for the cockpit."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from iot.product_research_view import research_state


class CourseEvidenceTests(unittest.TestCase):
    def test_course_receipts_and_summary_are_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "paderborn"
            work.mkdir()
            (root / "paderborn.json").write_text(json.dumps({
                "status": "course_prefix_passed", "kind": "course_mqtt"}))
            source = work / "iot.sqlite3"
            receiver = work / "course-receiver.sqlite3"
            with sqlite3.connect(source) as db:
                db.execute("CREATE TABLE iot_measurements (id INTEGER)")
                db.execute("INSERT INTO iot_measurements VALUES (1)")
                db.execute("CREATE TABLE iot_inference (stream_id TEXT, sequence INTEGER, result_json TEXT, decision_json TEXT, computed_at TEXT)")
                db.execute("INSERT INTO iot_inference VALUES (?, ?, ?, ?, ?)",
                           ("lab", 1, '{"decision":{"notification":1}}', '{}', "time"))
            db.close()
            with sqlite3.connect(receiver) as db:
                db.execute("CREATE TABLE course_receipts (stage TEXT, event_id TEXT, body TEXT)")
                for stage in ("event", "decision", "action", "approval_request"):
                    payload = {"action_id": stage, "tool": "test_tool",
                               "risk": "HIGH" if stage == "approval_request" else "LOW",
                               "message": "Fixture recommendation"}
                    db.execute("INSERT INTO course_receipts VALUES (?,?,?)",
                               (stage, "fixture-event", json.dumps({"payload": payload})))
                db.execute("CREATE TABLE course_approvals (action_id TEXT, decision TEXT, operator TEXT, reason TEXT, executed INTEGER)")
                db.execute("INSERT INTO course_approvals VALUES (?,?,?,?,?)",
                           ("approval_request", "reject", "fixture", "Insufficient evidence", 0))
            db.close()
            (work / "course-summary.json").write_text(json.dumps({
                "status": "course_prefix_passed", "run_id": "test-fixture",
                "live_ack_before_replay_end": True, "automated_approval_test": True,
                "classroom_contract_verified": False}))
            before = (source.read_bytes(), receiver.read_bytes())
            entry = research_state(root)["sources"][0]
            self.assertEqual(entry["results"], 1)
            self.assertFalse(entry["course"]["verified"])
            self.assertEqual(entry["status"], "acceptance evidence incomplete")
            self.assertEqual(entry["course"]["receipts"]["action"], 1)
            self.assertEqual(entry["course"]["actions"][0]["risk"], "HIGH")
            self.assertEqual(entry["course"]["reviews"][0]["decision"], "reject")
            self.assertEqual(entry["course"]["reviews"][0]["executed"], 0)
            self.assertTrue(entry["course"]["live_ack_before_replay_end"])
            self.assertFalse(entry["course"]["classroom_contract_verified"])
            self.assertEqual(before, (source.read_bytes(), receiver.read_bytes()))

    def test_complete_evidence_then_missing_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "paderborn"
            work.mkdir()
            (root / "paderborn.json").write_text(json.dumps({
                "status": "course_prefix_passed", "kind": "course_mqtt"}))
            summary = {"status": "course_prefix_passed", "run_id": "fixture",
                       "prefix": {"received": 30, "results": 30,
                                  "reference_matches": 30, "notifications": 2},
                       "live_ack_before_replay_end": True, "inference_restart_parity": True,
                       "delivery_retry_parity": True, "automated_approval_test": True}
            (work / "course-summary.json").write_text(json.dumps(summary))
            from contextlib import closing
            with closing(sqlite3.connect(work / "iot.sqlite3")) as db, db:
                db.execute("CREATE TABLE iot_measurements (id INTEGER)")
                db.executemany("INSERT INTO iot_measurements VALUES (?)", [(i,) for i in range(30)])
                db.execute("CREATE TABLE iot_inference (stream_id TEXT, sequence INTEGER, result_json TEXT, decision_json TEXT, computed_at TEXT)")
                db.executemany("INSERT INTO iot_inference VALUES (?,?,?,?,?)",
                    [("lab", i, json.dumps({"decision": {"notification": int(i < 2)}}), "{}", "time")
                     for i in range(30)])
            with closing(sqlite3.connect(work / "course-receiver.sqlite3")) as db, db:
                db.execute("CREATE TABLE course_receipts (stage TEXT, event_id TEXT, body TEXT)")
                for stage, count in (("event", 30), ("decision", 30), ("action", 30),
                                     ("approval_request", 2), ("approved_action", 1)):
                    for i in range(count):
                        body = json.dumps({"payload": {"action_id": stage+str(i)}})
                        db.execute("INSERT INTO course_receipts VALUES (?,?,?)", (stage, str(i), body))
                db.execute("CREATE TABLE course_approvals (action_id TEXT, decision TEXT, operator TEXT, reason TEXT, executed INTEGER)")
                db.executemany("INSERT INTO course_approvals VALUES (?,?,?,?,?)",
                    [("approval_request0", "approve", "fixture", "reviewed", 1),
                     ("approval_request1", "reject", "fixture", "insufficient", 0)])
            entry = research_state(root)["sources"][0]
            self.assertTrue(entry["course"]["verified"])
            self.assertEqual(entry["status"], "course_prefix_passed")
            with closing(sqlite3.connect(work / "course-receiver.sqlite3")) as db, db:
                db.execute("DELETE FROM course_receipts WHERE stage='approved_action'")
            entry = research_state(root)["sources"][0]
            self.assertFalse(entry["course"]["verified"])
            self.assertEqual(entry["status"], "acceptance evidence incomplete")

    def test_missing_database_with_pass_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "paderborn.json").write_text(json.dumps({
                "status": "course_prefix_passed", "kind": "course_mqtt"}))
            self.assertEqual(research_state(root)["sources"][0]["status"],
                             "acceptance evidence incomplete")

    def test_no_evidence_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "paderborn.json").write_text(json.dumps({
                "status": "running MQTT replay", "kind": "course_mqtt"}))
            entry = research_state(root)["sources"][0]
            self.assertEqual(entry["status"], "running MQTT replay")
            self.assertNotIn("course", entry)


if __name__ == "__main__":
    unittest.main()
