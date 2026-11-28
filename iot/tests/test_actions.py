import copy
import json
import tempfile
import unittest
from pathlib import Path
from iot.core import connect,utcnow
from iot.actions import advance,record
from iot.agent import decide_context
from healthcar.component_results import adapt_result,ResultInputError

ROOT=Path(__file__).resolve().parents[2]

class LifecycleTests(unittest.TestCase):
    def result(self,review=False,notification=False,status="available"):
        r=adapt_result(json.loads((ROOT/"examples/research_replay/battery_01.jsonl").read_text().splitlines()[0]))
        r["status"]=status
        r["unavailable_reason"]="missing_input" if status=="unavailable" else None
        r["decision"].update(review=review,notification=notification)
        return r

    def step(self,state,r,seq):
        return advance(state,r,decide_context(r),seq)

    def test_warning_gap_reassessment(self):
        state,event=self.step(None,self.result(True),1)
        self.assertEqual(event,"review_opened")
        state,event=self.step(state,self.result(True,True),2)
        self.assertEqual(event,"model_notification")
        state,event=self.step(state,self.result(status="unavailable"),3)
        self.assertEqual(state["status"],"awaiting_data")
        self.assertEqual(state["peak"],"warning")
        self.assertEqual(state["episode_start"],1)
        for seq in (4,5):
            state,event=self.step(state,self.result(),seq)
            self.assertEqual(state["status"],"reassessing")
        state,event=self.step(state,self.result(),6)
        self.assertEqual(event,"signal_subsided")
        self.assertIsNone(state["episode_start"])

    def test_transaction_and_mode_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                r=self.result(True,True)
                d=decide_context(r)
                with db:
                    record(db,"saved_result_playback","r","s",1,r,d,utcnow())
                    record(db,"frozen_model_inference_on_historical_measurements","r","s",1,r,d,utcnow())
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_advisory_log").fetchone()[0],2)
                with self.assertRaises(ResultInputError):
                    with db:
                        record(db,"saved_result_playback","r","s",2,r,d,utcnow())
                        record(db,"saved_result_playback","r","s",2,r,d,utcnow())
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_advisory_log").fetchone()[0],2)
                self.assertEqual(db.execute("SELECT MAX(last_sequence) FROM iot_advisory_state").fetchone()[0],1)
            finally:
                db.close()

    def test_missing_data_does_not_clear_episode(self):
        s,_=self.step(None,self.result(True,True),1)
        for seq in range(2,12):
            s,_=self.step(s,self.result(status="unavailable"),seq)
        self.assertEqual(s["episode_start"],1)
        self.assertEqual(s["peak"],"warning")
