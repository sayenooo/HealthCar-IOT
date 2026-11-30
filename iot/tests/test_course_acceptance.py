import tempfile
import unittest
from pathlib import Path
from iot.course_acceptance import run, expected_receipts, verify_receipts
from iot.core import connect
from iot.inference import init

class AcceptanceGate(unittest.TestCase):
    def test_missing_archive_does_not_create_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            work=root/"fresh"
            with self.assertRaises(ValueError):
                run(root/"missing.zip",work)
            self.assertFalse(work.exists())

    def test_empty_inference_is_not_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            from iot.course_loop import open_db, init_receiver
            root=Path(tmp)
            source,target=root/"source.db",root/"target.db"
            db=connect(source)
            try:
                init(db)
            finally:
                db.close()
            db=open_db(target)
            try:
                init_receiver(db)
            finally:
                db.close()
            self.assertEqual(expected_receipts(source,"demo"),{})
            with self.assertRaises(ValueError):
                verify_receipts(source,target,"demo")
