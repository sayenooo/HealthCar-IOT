"""Local integration checks; synthetic fixtures only, not a physical vehicle."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

class GatewayOnlyTests(unittest.TestCase):
    def test_gateway_only_and_persistence(self):
        with tempfile.TemporaryDirectory() as root:
            db=Path(root)/"vehicle.sqlite3"
            def free_port():
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1",0))
                    return sock.getsockname()[1]
            port=free_port()
            base=f"http://127.0.0.1:{port}"
            token="fixture-token-not-for-deployment-0001"
            env=dict(os.environ,HEALTHCAR_PILOT_TOKEN=token,HEALTHCAR_OPERATOR_TOKEN="")
            def start():
                proc=subprocess.Popen([sys.executable,"-m","iot.product_live","--port",str(port),"--db",str(db)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                return proc
            def state():
                with urlopen(base+"/api/state",timeout=2) as r:
                    return json.load(r)
            def ready(proc):
                for _ in range(80):
                    if proc.poll() is not None: self.fail("Gateway server exited")
                    try: return state()
                    except (OSError,URLError): time.sleep(.1)
                self.fail("Gateway server failed to start")
            def stop(proc):
                if proc.poll() is None: proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            def post(packet,credential=token):
                req=Request(base+"/api/telemetry",data=json.dumps(packet).encode(),
                    headers={"Content-Type":"application/json","Authorization":"Bearer "+credential},method="POST")
                with urlopen(req,timeout=3) as r: return json.load(r)
            proc=start()
            try:
                first=ready(proc)
                self.assertTrue(first["gateway_only"])
                self.assertEqual(first["assets"],[])
                packet=dict(asset="isolated-test-fixture",mode="gateway",seq=1,timestamp=time.time(),signals={"battery_soc_pct":53})
                for mode in ("bench","replay"):
                    with self.assertRaises(HTTPError) as err: post(dict(packet,mode=mode))
                    self.assertEqual(err.exception.code,400)
                    err.exception.close()
                with self.assertRaises(HTTPError) as err: post(packet,"invalid")
                self.assertEqual(err.exception.code,401)
                err.exception.close()
                self.assertTrue(post(packet)["stored"])
                self.assertFalse(post(packet)["stored"])
                self.assertEqual(state()["assets"][0]["count"],1)
            finally: stop(proc)
            port=free_port()
            base=f"http://127.0.0.1:{port}"
            proc=start()
            try:
                restored=ready(proc)
                self.assertEqual(restored["assets"][0]["asset"],"isolated-test-fixture")
                self.assertEqual(restored["assets"][0]["count"],1)
                self.assertFalse(post(packet)["stored"])
            finally: stop(proc)

if __name__=="__main__":
    unittest.main()
