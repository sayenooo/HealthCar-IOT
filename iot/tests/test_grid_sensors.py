import os
import tempfile
import unittest
from pathlib import Path
from itertools import islice
from iot.core import connect,utcnow
from iot.sensors import records,TOPIC_PREFIX
from iot.grid_sensors import manifest,GRID_SOURCES,THERMAL_CHANNELS
from iot.measurement_store import init,ingest_measurement
from healthcar.component_results import ResultInputError

class TestGridTransport(unittest.TestCase):
    def test_thermal_nulls_and_identity(self):
        m=manifest("thermal")
        session=next(iter(m["sessions"]))
        component,path,basis,representation,fields=GRID_SOURCES["thermal_grid"]
        row=dict(schema_version="healthcar.iot.measurement.v1",component=component,source="thermal_grid",
                 asset_id=session.split("_")[0],stream_id="thermal_grid_"+session,sequence=1,
                 source_clock=m["sessions"][session][1],clock_basis=basis,representation=representation,
                 measurements=dict.fromkeys(fields),context=dict(session_id=session,**{c+"_source_time":None for c in THERMAL_CHANNELS}),
                 provenance=dict(path=path,sha256=m["files_sha256"][path],line=2),run_id="contract_test",published_at=utcnow())
        # Constructed contract fixture, not historical evidence.
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                init(db)
                self.assertTrue(ingest_measurement(db,row,TOPIC_PREFIX+component))
                self.assertFalse(ingest_measurement(db,row,TOPIC_PREFIX+component))
                with self.assertRaises(ResultInputError):
                    ingest_measurement(db,dict(row,asset_id="wrong"),TOPIC_PREFIX+component)
            finally:
                db.close()

    def check_archive(self,source,env):
        path=os.environ.get(env)
        if not path:
            self.skipTest("original ZIP required")
        rows=list(islice(records(source,archive=path),30))
        self.assertEqual(len(rows),30)
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"test.db")
            try:
                init(db)
                for row in rows:
                    msg=dict(row,run_id="grid",published_at=utcnow())
                    self.assertTrue(ingest_measurement(db,msg,TOPIC_PREFIX+row["component"]))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0],30)
            finally:
                db.close()

    def test_thermal_original(self):
        self.check_archive("thermal_grid","HEALTHCAR_THERMAL_ZIP")

    def test_charging_original(self):
        self.check_archive("charging_grid","HEALTHCAR_CHARGING_ZIP")
