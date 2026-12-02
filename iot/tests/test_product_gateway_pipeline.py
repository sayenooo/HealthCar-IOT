"""Isolated full gateway-path test using deliberately synthetic fixtures.

Gateway mode here tests the production input contract only. No physical
connection, persistent user database or browser is used.
"""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import urlopen
from iot.product_vehicle_preflight import demo, inspect

class GatewayPipelineTests(unittest.TestCase):
    def test_external_export_to_agent_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "isolated.sqlite3"
            token = secrets.token_hex(32)
            env = dict(os.environ, HEALTHCAR_PILOT_TOKEN=token,
                       HEALTHCAR_OPERATOR_TOKEN="")
            alias = "synthetic-gateway-contract-test"
            old_alias = "synthetic-stale-contract-test"
            mapping, records = demo()
            mapping.update(asset=alias, mode="gateway")
            profiles = root / "profiles.json"
            profiles.write_text(json.dumps({"profiles":[
                {"asset":a,"mode":"gateway","limits":{"battery_soc_pct":{"target_min":75}}}
                for a in (alias,old_alias)]}), encoding="utf-8")
            mp = root / "mapping.json"
            feed = root / "feed.jsonl"
            def state(port, endpoint="/api/state"):
                with urlopen(f"http://127.0.0.1:{port}"+endpoint, timeout=5) as response:
                    return json.load(response)
            def start():
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1",0))
                    port = sock.getsockname()[1]
                proc = subprocess.Popen([sys.executable,"-m","iot.product_live",
                    "--port",str(port),"--db",str(db),"--profiles",str(profiles)],
                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(100):
                    if proc.poll() is not None:
                        stop(proc)
                        self.fail("Isolated gateway exited")
                    try:
                        return proc,port,state(port)
                    except (OSError,URLError):
                        time.sleep(.1)
                stop(proc)
                self.fail("Isolated gateway did not start")
            def stop(proc):
                if proc.poll() is None:
                    proc.terminate()
                    try: proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
            def send(port, m, rows):
                mp.write_text(json.dumps(m),encoding="utf-8")
                feed.write_text("\n".join(json.dumps(row) for row in rows)+"\n",encoding="utf-8")
                return subprocess.run([sys.executable,"-m","iot.product_gateway",
                    "--mapping",str(mp),"--input",str(feed),"--port",str(port)],
                    env=env,capture_output=True,text=True,timeout=60)
            def by_asset(port, alias):
                return next(a for a in state(port)["assets"] if a["asset"]==alias)
            proc,port,initial = start()
            try:
                self.assertTrue(initial["gateway_only"])
                self.assertEqual(initial["assets"],[])
                end = time.time()-1
                fresh = [dict(row,timestamp=end-(39-i)*5) for i,row in enumerate(records)]
                report = inspect(mapping,fresh)
                self.assertEqual(report["records"],40)
                self.assertFalse(report["physical_vehicle_verified"])
                result = send(port,mapping,fresh)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout.count(" stored"),40)
                asset = by_asset(port,alias)
                self.assertEqual(asset["count"],40)
                signals = {s["channel"]:s for s in asset["signals"]}
                self.assertEqual(len(signals),5)
                for channel,s in signals.items():
                    self.assertFalse(s["stale"],channel)
                    self.assertEqual(s["ml_shadow"]["status"],"experimental_forecast",channel)
                    self.assertIs(s["agent_context"]["model"]["used_for_alerts"],False)
                soc = signals["battery_soc_pct"]
                self.assertAlmostEqual(soc["value"],72.2)
                self.assertEqual(soc["assessment"]["status"],"target_below")
                self.assertEqual(soc["agent_context"]["history"]["direction"],"decreasing")
                def open_alerts(port):
                    return [n for n in state(port,"/api/notifications")["notifications"]
                            if n["asset"]==alias and n["lifecycle"]=="open"]
                self.assertEqual(len(open_alerts(port)),1)
                duplicate = send(port,mapping,fresh)
                self.assertEqual(duplicate.returncode,0,duplicate.stderr)
                self.assertEqual(duplicate.stdout.count(" duplicate"),40)
                self.assertEqual(by_asset(port,alias)["count"],40)
                bad = dict(fresh[-1],seq=41,timestamp=end+1,
                           measurements={"soc":{"value":60,"unit":"V"}})
                invalid = send(port,mapping,[bad])
                self.assertNotEqual(invalid.returncode,0)
                self.assertEqual(by_asset(port,alias)["count"],40)
                stale = send(port,dict(mapping,asset=old_alias),records)
                self.assertEqual(stale.returncode,0,stale.stderr)
                for s in by_asset(port,old_alias)["signals"]:
                    self.assertTrue(s["stale"])
                    self.assertEqual(s["assessment"]["status"],"stale")
                    self.assertEqual(s["ml_shadow"]["status"],"stale")
                    self.assertIsNone(s["agent_context"]["model"])
                # A second source must not affect the fresh source's counts.
                self.assertEqual(by_asset(port,alias)["count"],40)
                self.assertEqual(len(open_alerts(port)),1)
            finally:
                stop(proc)
            proc,port,restored = start()
            try:
                self.assertTrue(restored["gateway_only"])
                self.assertEqual({a["asset"]:a["count"] for a in restored["assets"]},
                                 {alias:40,old_alias:40})
                self.assertEqual(len(open_alerts(port)),1)
                print("GATEWAY PIPELINE PASS (isolated synthetic contract test; not vehicle acceptance)",flush=True)
            finally:
                stop(proc)

if __name__=="__main__":
    unittest.main()
