import tempfile
import unittest
from pathlib import Path
from iot.core import connect,utcnow
from iot.sensors import records,TOPIC_PREFIX
from iot.measurement_store import init,ingest_measurement

class MotorMeasurements(unittest.TestCase):
    def test_pinned_features(self):
        a=list(records("paderborn"))
        b=list(records("pronostia"))
        self.assertEqual(len(a),952)
        self.assertEqual(len(b),7532)
        self.assertEqual(len({r["asset_id"] for r in a}),12)
        self.assertEqual(len({r["asset_id"] for r in b}),6)
        for row in a+b:
            self.assertNotIn("label",row["measurements"])
            self.assertNotIn("estimate",row["measurements"])
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"motor.db")
            try:
                init(db)
                for row in a[:3]+b[:3]:
                    msg=dict(row,run_id="motor",published_at=utcnow())
                    self.assertTrue(ingest_measurement(db,msg,TOPIC_PREFIX+"motor"))
                    self.assertFalse(ingest_measurement(db,msg,TOPIC_PREFIX+"motor"))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0],6)
            finally:
                db.close()
