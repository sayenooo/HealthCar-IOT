"""Run against a local Mosquitto broker; assert delivery to SQLite, not only PUBACK."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from iot.core import connect

@unittest.skipUnless(os.environ.get("HEALTHCAR_MQTT_E2E") == "1", "explicit broker test")
class TestBroker(unittest.TestCase):
    def test_full_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp)/"e2e.db")
            log_path = Path(tmp)/"subscriber.log"
            with log_path.open("w") as log:
                worker = subprocess.Popen([sys.executable,"-m","iot.subscriber","--db",db_path],stdout=log,stderr=log)
                try:
                    for _ in range(100):
                        if "READY:" in log_path.read_text():
                            break
                        if worker.poll() is not None:
                            self.fail("subscriber exited")
                        time.sleep(.1)
                    else:
                        self.fail("subscriber not ready: "+log_path.read_text())
                    subprocess.run([sys.executable,"-m","iot.replay","--delay","0.05"],check=True,timeout=30)
                    for _ in range(100):
                        db = connect(db_path)
                        try:
                            counts = db.execute("SELECT COUNT(*), COUNT(DISTINCT component), COUNT(DISTINCT task) FROM iot_events").fetchone()
                        finally:
                            db.close()
                        if tuple(counts) == (15,5,11):
                            break
                        time.sleep(.1)
                    self.assertEqual(tuple(counts),(15,5,11),log_path.read_text())
                    subprocess.run([sys.executable,"-m","iot.sensors","--source","bmw","--limit","3","--delay","0"],check=True,timeout=30)
                    subprocess.run([sys.executable,"-m","iot.sensors","--source","nasa","--limit","3","--delay","0"],check=True,timeout=30)
                    subprocess.run([sys.executable,"-m","iot.sensors","--source","paderborn","--limit","3","--delay","0"],check=True,timeout=30)
                    subprocess.run([sys.executable,"-m","iot.sensors","--source","pronostia","--limit","3","--delay","0"],check=True,timeout=30)
                    for _ in range(100):
                        db=connect(db_path)
                        try:
                            count=db.execute("SELECT COUNT(*) FROM iot_measurements").fetchone()[0]
                        finally:
                            db.close()
                        if count==12:
                            break
                        time.sleep(.1)
                    self.assertEqual(count,12,log_path.read_text())
                    self.assertNotIn("REJECTED",log_path.read_text())
                finally:
                    worker.terminate()
                    worker.wait(timeout=10)
