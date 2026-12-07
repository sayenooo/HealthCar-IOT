import unittest
from unittest.mock import patch
from iot.defense_evidence_export import report
from iot.product_research_view import COURSE_RECEIPTS


class EvidenceExportTests(unittest.TestCase):
    def test_incomplete(self):
        with patch("iot.defense_evidence_export.research_state", return_value={"sources": []}):
            self.assertEqual(report("unused", "automatic")["status"], "INCOMPLETE")

    def test_modes_and_redaction(self):
        course = dict(run_id="a"*32, receipts=COURSE_RECEIPTS.copy(), verified=True,
                      status="course_prefix_passed", live_ack_before_replay_end=True,
                      inference_restart_parity=True, delivery_retry_parity=True,
                      automated_approval_test=True,
                      reviews=[{"decision":"approve","executed":1,"operator":"private-name","reason":"private-reason"},
                               {"decision":"reject","executed":0}])
        entry = dict(source="paderborn", status="course_prefix_passed", received=30,
                     results=30, notifications=2, course=course, error="private-path")
        with patch("iot.defense_evidence_export.research_state", return_value={"sources":[entry]}):
            result = report("unused", "automatic")
            self.assertEqual(result["status"], "RECORDED_EVIDENCE_MATCH")
            self.assertNotIn("private-", str(result))
            self.assertEqual(report("unused", "manual")["status"], "INCOMPLETE")
            entry["status"] = course["status"] = "manual_ready"
            course.update(automated_approval_test=False, verified=False)
            self.assertEqual(report("unused", "manual")["status"], "RECORDED_EVIDENCE_MATCH")
            course["reviews"][1]["executed"] = 1
            self.assertEqual(report("unused", "manual")["status"], "INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
