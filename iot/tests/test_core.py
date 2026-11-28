import copy
import json
import tempfile
import unittest
from pathlib import Path
from iot.core import connect, envelope, ingest, TOPIC, decide
from iot.replay import records
from healthcar.component_results import adapt_result, ResultInputError

ROOT = Path(__file__).resolve().parents[2]

class TestIoT(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = connect(Path(self.tmp.name)/"test.db")
        self.events = list(records(ROOT/"examples/research_replay/scenario.json"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def add(self, stream, seq, event, run="run"):
        return ingest(self.db,envelope(run,stream,seq,event),TOPIC+event["component"])

    def test_all_research_streams(self):
        self.assertEqual(len(self.events),15)
        for stream,seq,event in self.events:
            self.assertTrue(self.add(stream,seq,event))
            self.assertFalse(self.add(stream,seq,event))
        rows = self.db.execute("SELECT * FROM iot_events").fetchall()
        self.assertEqual(len(rows),15)
        self.assertEqual(len({r["component"] for r in rows}),5)
        self.assertEqual(len({r["task"] for r in rows}),11)
        self.assertEqual(sum(json.loads(r["result_json"])["status"]=="unavailable" for r in rows),4)
        self.assertTrue(all(json.loads(r["result_json"])["physical_failure_probability"] is None for r in rows))

    def test_sequence_and_conflict(self):
        stream,seq,event = self.events[0]
        with self.assertRaises(ResultInputError):
            self.add(stream,2,event)
        self.assertTrue(self.add(stream,seq,event))
        modified = dict(event,recommendation="different")
        with self.assertRaises(ResultInputError):
            self.add(stream,seq,modified)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM iot_events").fetchone()[0],1)
        self.assertTrue(self.add(stream,seq,event,run="other"))

    def test_topic_mismatch(self):
        stream,seq,event = self.events[0]
        with self.assertRaises(ResultInputError):
            ingest(self.db,envelope("run",stream,seq,event),TOPIC+"wrong")

    def test_agent_branches(self):
        unavailable = next(adapt_result(e) for _,_,e in self.events if adapt_result(e)["status"]=="unavailable")
        available = next(adapt_result(e) for _,_,e in self.events if adapt_result(e)["status"]=="available")
        self.assertEqual(decide(unavailable)["action"],"request_observations")
        # Fabricated flags exercise policy branches only, not scientific evidence.
        previous = decide(unavailable)
        for review,notification,expected in [(False,False,"continue_monitoring"),(True,False,"recommend_inspection"),(True,True,"early_warning")]:
            result = copy.deepcopy(available)
            result["decision"].update(review=review,notification=notification)
            action = decide(result,previous)
            self.assertEqual(action["action"],expected)
            self.assertEqual(action["prior_action"],previous["action"])
            self.assertTrue(action["informational_only"])

if __name__=="__main__":
    unittest.main()
