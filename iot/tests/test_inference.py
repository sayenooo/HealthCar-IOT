import tempfile
import unittest
from pathlib import Path
from iot.core import connect,encode,utcnow
from iot.inference import init,accept
from iot.sensors import records
from healthcar.component_results import adapt_result,ResultInputError
import json

ROOT=Path(__file__).resolve().parents[2]

class Stub:
    # Contract fixture only; not a trained model.
    hash="test"
    def step(self,msg):
        raw=json.loads((ROOT/"examples/research_replay/battery_01.jsonl").read_text().splitlines()[0])
        return [adapt_result(raw)]

class InferenceTest(unittest.TestCase):
    def test_persistence_and_source_match(self):
        row=next(records("bmw"))
        msg=dict(row,run_id="test",published_at=utcnow())
        expected={(row["stream_id"],1):encode(row)}
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                init(db)
                self.assertEqual(accept(db,msg,Stub(),expected),1)
                self.assertEqual(accept(db,msg,Stub(),expected),0)
                changed=dict(msg,measurements=dict(msg["measurements"],voltage_v=0))
                with self.assertRaises(ResultInputError):
                    accept(db,changed,Stub(),expected)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_inference").fetchone()[0],1)
            finally:
                db.close()
