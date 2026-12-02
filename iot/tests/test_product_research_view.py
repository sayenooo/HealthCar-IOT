import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from iot.product_research_view import research_state

class ProductResearchViewTests(unittest.TestCase):
    def test_disabled_and_empty(self):
        self.assertFalse(research_state(None)["enabled"])
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(research_state(root)["sources"],[])

    def test_pending_and_failed_worker_without_database(self):
        with tempfile.TemporaryDirectory() as root:
            for source,status in (("bmw","pending"),("igbt","failed")):
                (Path(root)/(source+".json")).write_text(json.dumps({"status":status}))
            self.assertEqual({x["source"]:x["status"] for x in research_state(root)["sources"]},{"bmw":"pending","igbt":"failed"})

    def test_reads_only_named_source_and_warning_history(self):
        with tempfile.TemporaryDirectory() as root:
            work=Path(root)/"paderborn"
            work.mkdir()
            path=work/"iot.sqlite3"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE iot_measurements (payload TEXT)")
                db.execute("INSERT INTO iot_measurements VALUES ('{}')")
                db.execute("CREATE TABLE iot_inference (stream_id TEXT,sequence INTEGER,result_json TEXT,decision_json TEXT,computed_at TEXT)")
                db.execute("INSERT INTO iot_inference VALUES (?,?,?,?,?)",("paderborn_test",1,json.dumps({"decision":{"notification":True}}),json.dumps({"action":"early_warning"}),"test"))
                db.commit()
            state=research_state(root)
            src=state["sources"][0]
            self.assertEqual(src["source"],"paderborn")
            self.assertEqual((src["received"],src["results"],src["notifications"]),(1,1,1))
            self.assertEqual(src["alerts"][0]["agent"]["action"],"early_warning")
            self.assertEqual(src["status"],"partial / not confirmed complete")
            self.assertFalse((work/"complete.json").exists())
            (work/"complete.json").write_text("{}")
            self.assertEqual(research_state(root)["sources"][0]["status"],"computed")

if __name__=="__main__":
    unittest.main()
