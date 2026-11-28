import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from iot.core import connect,encode,utcnow
from iot.measurement_store import init,ingest_measurement
from iot.inference import init as init_inference,accept
from iot.sensors import records
from iot.dashboard_bundle import AcceptanceBundle
from iot import dashboard_data as data
from healthcar.component_results import adapt_result

ROOT=Path(__file__).resolve().parents[2]

class Stub:
    hash="fixture"
    def step(self,msg):
        raw=json.loads((ROOT/"examples/research_replay/battery_01.jsonl").read_text().splitlines()[0])
        return [adapt_result(raw)]

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.source="bmw"
        self.run="fixture"
        self.path=self.root/self.source/"iot.sqlite3"
        self.path.parent.mkdir()
        db=connect(self.path)
        try:
            init(db)
            init_inference(db)
            row=next(records("bmw"))
            self.stream=row["stream_id"]
            msg=dict(row,run_id=self.run,published_at=utcnow())
            ingest_measurement(db,msg,"healthcar/v1/measurements/battery")
            accept(db,msg,Stub(),{(self.stream,1):encode(row)})
        finally:
            db.close()
        self.report=dict(status="passed",validation_mode="full",tracked_changes=False,revision="fixture",preflight={"fixture":{"passed":True}},
                         gates={self.source:dict(source=self.source,run_id=self.run,status="passed",received=1,results=1,available=1,notifications=0,reference_matches=1,restart_parity=True)})
        self.save()
        self.addCleanup(patch.stopall)
        patch("iot.dashboard_bundle.SOURCES",("bmw",)).start()
        patch("iot.dashboard_bundle.validate_summary",return_value=True).start()

    def save(self):
        (self.root/"acceptance.json").write_text(json.dumps(self.report))

    def test_federation_and_read_only(self):
        with AcceptanceBundle(self.root) as b:
            self.assertEqual(b.overview()["battery"]["results"],1)
            self.assertEqual(list(b.streams("battery")),[(self.run,self.stream)])
            db=b.connection(self.run)
            self.assertEqual(len(data.measurement_rows(db,data.FRESH,self.run,self.stream)),1)
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM iot_measurements")
            self.assertEqual(b.streams("charging"),{})

    def test_reject_partial_and_inconsistent(self):
        self.report["status"]="running"
        self.save()
        with self.assertRaises(ValueError):
            AcceptanceBundle(self.root)
        self.report["status"]="passed"
        self.report["gates"]["bmw"]["received"]=2
        self.save()
        with AcceptanceBundle(self.root) as b:
            with self.assertRaisesRegex(ValueError,"coverage differs"):
                b.overview()

    def test_streamlit_acceptance_view(self):
        from streamlit.testing.v1 import AppTest
        with patch.dict(os.environ,{"HEALTHCAR_IOT_ACCEPTANCE_DIR":str(self.root)}):
            app=AppTest.from_file(str(ROOT/"iot/dashboard.py"),default_timeout=30).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertTrue(any(x.label=="Open Battery" for x in app.button))
            next(x for x in app.button if x.label=="Open Battery").click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertEqual(app.radio(key="healthcar_view").value,"Monitoring")
            toggle=next(x for x in app.checkbox if x.label=="Show sensor telemetry & source data")
            toggle.check().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertTrue(any(x.label=="Measurement channel" for x in app.selectbox))
            for view,heading in (("AI Agent","Agent decisions"),("History","Evidence & history")):
                app.radio(key="healthcar_view").set_value(view).run()
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
                self.assertTrue(any(x.value==heading for x in app.subheader))
            app.radio(key="healthcar_component").set_value("motor").run()
            self.assertFalse(app.exception)
            self.assertTrue(any("No records" in x.value for x in app.info))
