import copy
import json
import tempfile
import unittest
from pathlib import Path
from iot.core import connect,utcnow
from iot.sensors import records
from iot.measurement_store import init,ingest_measurement
from iot.agent import decide_context
from iot.actions import record
from healthcar.component_results import adapt_result

ROOT=Path(__file__).resolve().parents[2]

class MotorScopeTests(unittest.TestCase):
    def test_all_paderborn_measurement_sequences(self):
        rows=list(records("paderborn"))
        self.assertEqual(len(rows),952)
        self.assertGreater(len({r["stream_id"] for r in rows}),12)
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                init(db)
                for row in rows:
                    self.assertTrue(ingest_measurement(db,dict(row,run_id="r",published_at=utcnow()),"healthcar/v1/measurements/motor"))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0],952)
            finally:
                db.close()

    def test_per_record_identity_retained_but_advisory_scope_stable(self):
        # Constructed policy fixture, not new model evidence.
        r=adapt_result(json.loads((ROOT/"examples/research_replay/battery_01.jsonl").read_text().splitlines()[0]))
        r["identity"].update(component="motor",asset_id="PADERBORN_fixture",source_id="file1.mat")
        r["status"]="available"
        r["decision"].update(review=True,notification=True)
        msg=dict(source="paderborn",source_clock=1,stream_id="paderborn_fixture_regime",measurements={},provenance={})
        d=decide_context(r,measurement=msg)
        r2=copy.deepcopy(r)
        r2["identity"]["source_id"]="file2.mat"
        r2["decision"]["notification"]=False
        d2=decide_context(r2,[r],d,measurement=msg)
        self.assertEqual(d2["context"]["consecutive_reviews"],2)
        self.assertEqual(d2["evidence"]["identity"]["source_id"],"file2.mat")
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                with db:
                    record(db,"frozen_model_inference_on_historical_measurements","r",msg["stream_id"],1,r,d,utcnow(),msg)
                    record(db,"frozen_model_inference_on_historical_measurements","r",msg["stream_id"],2,r2,d2,utcnow(),msg)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_advisory_state").fetchone()[0],1)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_advisory_log WHERE transition='model_notification'").fetchone()[0],1)
            finally:
                db.close()
