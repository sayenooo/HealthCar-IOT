import copy
import json
import unittest
from pathlib import Path
from healthcar.component_results import adapt_result
from iot.agent import decide_context
from iot.agent_tools import build_plan

ROOT = Path(__file__).resolve().parents[2]


class CourseTools(unittest.TestCase):
    def setUp(self):
        self.result = adapt_result(json.loads(
            (ROOT / "examples/research_replay/battery_01.jsonl").read_text().splitlines()[0]))
        self.result["status"] = "available"
        self.result["decision"].update(review=False, notification=False)

    def plan(self, result, **kwargs):
        return build_plan(result, decide_context(result),
                          run_id="demo", stream_id="battery", sequence=1, **kwargs)

    def test_normal_is_deterministic_and_nonmutating(self):
        original = copy.deepcopy(self.result)
        plan = self.plan(self.result)
        self.assertEqual(plan, self.plan(self.result))
        self.assertEqual(self.result, original)
        self.assertEqual([x["tool"] for x in plan["tool_calls"]],
                         ["get_component_health", "get_sensor_history", "get_prediction"])
        self.assertEqual(len(plan["proposals"]), 1)
        self.assertEqual(plan["proposals"][0]["status"], "ready")

    def test_warning_and_high_risk_proposal_are_separate(self):
        self.result["decision"].update(review=True, notification=True)
        warning, ticket = self.plan(self.result)["proposals"]
        self.assertEqual(warning["tool"], "create_warning")
        self.assertFalse(warning["approval_required"])
        self.assertEqual(ticket["tool"], "request_maintenance_ticket")
        self.assertTrue(ticket["approval_required"])
        self.assertEqual(ticket["status"], "pending_approval")
        self.assertNotEqual(warning["action_id"], ticket["action_id"])

    def test_missing_data_only_requests_observations(self):
        self.result["status"] = "unavailable"
        self.result["unavailable_reason"] = "missing_input"
        plan = self.plan(self.result)
        self.assertEqual([x["tool"] for x in plan["proposals"]], ["request_observations"])

    def test_reject_inconsistent_decision(self):
        decision = decide_context(self.result)
        decision["action"] = "early_warning"
        with self.assertRaises(ValueError):
            build_plan(self.result, decision, run_id="demo", stream_id="battery", sequence=1)

    def test_review_and_event_identity(self):
        self.result["decision"]["review"] = True
        plan = self.plan(self.result)
        self.assertEqual(plan["proposals"][0]["risk"], "MEDIUM")
        other = build_plan(self.result, decide_context(self.result),
                           run_id="demo", stream_id="battery", sequence=2)
        self.assertNotEqual(plan["event_id"], other["event_id"])
