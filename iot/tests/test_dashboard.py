import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from iot.core import connect,envelope,ingest,TOPIC,utcnow
from iot.measurement_store import init,ingest_measurement
from iot.inference import init as init_inference
from iot.replay import records
from iot.sensors import records as measurement_records
from iot import dashboard_data as data

ROOT=Path(__file__).resolve().parents[2]

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"dashboard.db"
        self.db=connect(self.path)
        init(self.db)
        init_inference(self.db)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def seed(self):
        for stream,seq,event in records(ROOT/"examples/research_replay/scenario.json"):
            ingest(self.db,envelope("archived",stream,seq,event),TOPIC+event["component"])
        row=next(measurement_records("bmw"))
        ingest_measurement(self.db,dict(row,run_id="fresh",published_at=utcnow()),"healthcar/v1/measurements/battery")
        return row

    def test_mode_and_source_isolation(self):
        row=self.seed()
        archived=data.overview(self.db,data.ARCHIVED)
        fresh=data.overview(self.db,data.FRESH)
        self.assertEqual(sum(x["results"] for x in archived.values()),15)
        self.assertEqual(sum(x["results"] for x in fresh.values()),0)
        self.assertEqual(fresh["battery"]["measurements"],1)
        self.assertEqual(set(fresh),set(data.COMPONENTS))
        self.assertEqual(list(data.streams(self.db,data.FRESH,"battery")),[("fresh",row["stream_id"])])
        self.assertEqual(data.measurement_rows(self.db,data.ARCHIVED,"fresh",row["stream_id"]),[])
        self.assertEqual(data.task_options(self.db,data.FRESH,"fresh",row["stream_id"]),[])
        run,stream=next(iter(data.streams(self.db,data.ARCHIVED,"battery")))
        task,horizon=data.task_options(self.db,data.ARCHIVED,run,stream)[0]
        rows=data.result_rows(self.db,data.ARCHIVED,run,stream,task,horizon)
        self.assertTrue(rows)
        self.assertTrue(all(r["result"]["task"]==task for r in rows))
        self.assertEqual(len(data.chart_rows(rows)),len(rows))

    def test_streamlit_empty_and_seeded(self):
        from streamlit.testing.v1 import AppTest
        with patch.dict(os.environ,{"HEALTHCAR_IOT_DB":str(self.path)}):
            app=AppTest.from_file(str(ROOT/"iot/dashboard.py"),default_timeout=30).run()
            self.assertFalse(app.exception)
            app.radio(key="healthcar_view").set_value("Monitoring").run()
            self.assertTrue(any("No records" in x.value for x in app.info))
            self.seed()
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any("No model results yet" in x.value for x in app.info))
            app.radio(key="healthcar_mode").set_value(data.ARCHIVED).run()
            self.assertFalse(app.exception)
            app.radio(key="healthcar_view").set_value("AI Agent").run()
            self.assertFalse(app.exception)
            self.assertTrue(any(x.value=="Agent decisions" for x in app.subheader))
