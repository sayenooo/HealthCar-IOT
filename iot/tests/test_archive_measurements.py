import os
import tempfile
import unittest
from pathlib import Path
from iot.core import connect,utcnow
from iot.sensors import records,TOPIC_PREFIX
from iot.packages import VerifiedArchive
from iot.measurement_store import init,ingest_measurement
from healthcar.component_results import ResultInputError

class ArchiveTests(unittest.TestCase):
    def test_reject_unverified_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"wrong.zip"
            archive.write_bytes(b"untrusted")
            with self.assertRaises(ResultInputError):
                with VerifiedArchive("inverter",archive):
                    self.fail("unverified archive opened")

    def test_missing_archive(self):
        with self.assertRaises(ResultInputError):
            list(records("igbt"))

    @unittest.skipUnless(os.environ.get("HEALTHCAR_INVERTER_ZIP"),"original ZIP required")
    def test_original_inverter(self):
        rows=list(records("igbt",archive=os.environ["HEALTHCAR_INVERTER_ZIP"]))
        self.assertEqual(len(rows),622)
        self.assertEqual(len({r["asset_id"] for r in rows}),4)
        self.assertEqual(len({r["stream_id"] for r in rows}),7)
        with tempfile.TemporaryDirectory() as tmp:
            db=connect(Path(tmp)/"iot.db")
            try:
                init(db)
                for row in rows:
                    msg=dict(row,run_id="archive_test",published_at=utcnow())
                    self.assertTrue(ingest_measurement(db,msg,TOPIC_PREFIX+"inverter"))
                    self.assertFalse(ingest_measurement(db,msg,TOPIC_PREFIX+"inverter"))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0],622)
            finally:
                db.close()
