import tempfile
import unittest
from pathlib import Path
from iot.core import connect, utcnow
from iot.sensors import records,TOPIC
from iot.measurement_store import init,ingest_measurement
from healthcar.component_results import ResultInputError

class MeasurementTest(unittest.TestCase):
    def test_source_tables(self):
        b=list(records("bmw"))
        n=list(records("nasa"))
        self.assertEqual(len(b),555)
        self.assertGreater(len(n),100)
        self.assertEqual(b[0]["measurements"]["voltage_v"],391.2145)
        self.assertEqual(n[0]["measurements"]["capacity_ah"],1.856487)
        self.assertNotIn("estimate",b[0]["measurements"])
        self.assertNotIn("previous_voltage_v",b[0]["measurements"])

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                init(db)
                rows=list(records("bmw"))[:3]
                for row in rows:
                    msg=dict(row,run_id="test",published_at=utcnow())
                    self.assertTrue(ingest_measurement(db,msg,TOPIC))
                    self.assertFalse(ingest_measurement(db,msg,TOPIC))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0],3)
                with self.assertRaises(ResultInputError):
                    ingest_measurement(db,dict(msg,sequence=99),TOPIC)
            finally:
                db.close()
