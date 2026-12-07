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
            self.assertEqual(entry["course"]["receipts"]["action"], 1)
            self.assertEqual(entry["course"]["actions"][0]["risk"], "HIGH")
            self.assertEqual(entry["course"]["reviews"][0]["decision"], "reject")
            self.assertEqual(entry["course"]["reviews"][0]["executed"], 0)
            self.assertTrue(entry["course"]["live_ack_before_replay_end"])
            self.assertFalse(entry["course"]["classroom_contract_verified"])
            self.assertEqual(before, (source.read_bytes(), receiver.read_bytes()))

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
