import copy
import json
import unittest
from pathlib import Path
from healthcar.component_results import adapt_result
from iot.agent import decide_context,WINDOW,VERSION

ROOT=Path(__file__).resolve().parents[2]

class ContextAgent(unittest.TestCase):
    def setUp(self):
        self.result=adapt_result(json.loads((ROOT/"examples/research_replay/battery_01.jsonl").read_text().splitlines()[0]))
        self.result["status"]="available"
        self.result["decision"].update(review=False,notification=False)

    def flag(self,review=False,notification=False,status="available"):
        r=copy.deepcopy(self.result)
        r["status"]=status
        r["decision"].update(review=review,notification=notification)
        r["unavailable_reason"]="missing_input" if status=="unavailable" else None
        return r

    def test_repeated_review(self):
        r=self.flag(True)
        decision=decide_context(r,[r,r])
        self.assertEqual(decision["policy_version"],VERSION)
        self.assertEqual(decision["reason"],"repeated_original_review")
        self.assertEqual(decision["context"]["consecutive_reviews"],3)
        self.assertEqual(decision["action"],"recommend_inspection")
        self.assertTrue(decision["informational_only"])
        self.assertFalse(r["decision"]["notification"])

    def test_warning_priority_and_missing_data(self):
        r=self.flag(True,True)
        warning=decide_context(r)
        self.assertEqual(warning["action"],"early_warning")
        missing=decide_context(self.flag(status="unavailable"),[r],warning)
        self.assertEqual(missing["action"],"request_observations")
        self.assertEqual(missing["prior_action"],"early_warning")
        self.assertIn("unresolved",missing["recommendation"])
        recovered=decide_context(self.flag(),[r],missing)
        self.assertEqual(recovered["reason"],"reassess_recent_review")

    def test_scope_and_window(self):
        r=self.flag(True)
        other=copy.deepcopy(r)
        other["identity"]["asset_id"]="different"
        d=decide_context(r,[r]*10+[other])
        self.assertEqual(d["context"]["window_records"],WINDOW)
        self.assertEqual(d["context"]["review_flags"],WINDOW)
        self.assertEqual(decide_context(r,[other])["context"]["window_records"],1)
        gap=self.flag(status="unavailable")
        self.assertEqual(decide_context(r,[r,gap])["context"]["consecutive_reviews"],1)
        self.assertEqual(decide_context(r,[r,r]),decide_context(r,[r,r]))
