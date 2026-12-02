"""End-to-end synthetic regression check through the authenticated product API.

Creates an independent bench asset, never a gateway asset or a real vehicle.
The linear ramps are deliberate test fixtures, not measured EV behavior.
"""
import argparse
import json
import math
import os
import time
from uuid import uuid4
from urllib.request import Request, urlopen

RAMPS = {
    "battery_soc_pct": (80, -0.2),
    "motor_rpm": (2000, 5),
    "inverter_temp_c": (25, 0.2),
    "coolant_temp_c": (20, 0.2),
    "charging_current_a": (10, 0.2),
}
SAMPLES = 40
CADENCE = 5

def frames(asset, end):
    for i in range(SAMPLES):
        signals = {channel: initial + step*i for channel, (initial, step) in RAMPS.items()}
        signals["battery_voltage_v"] = 374
        yield dict(asset=asset, mode="bench", seq=i+1,
                   timestamp=end-(SAMPLES-1-i)*CADENCE, signals=signals)

def verify(asset):
    if asset["mode"] != "bench" or asset["count"] != SAMPLES:
        raise RuntimeError("Wrong source or measurement count")
    signals = {s["channel"]: s for s in asset["signals"]}
    for channel, (initial, step) in RAMPS.items():
        s = signals[channel]
        m = s["ml_shadow"]
        expected = initial + step*(SAMPLES-1+30//CADENCE)
        if (s["stale"] or m["status"] != "experimental_forecast"
                or not math.isclose(m["value"], expected, abs_tol=1e-6)
                or m["evaluation_count"] != 8
                or not m["mae"] < .9*m["baseline_mae"]
                or s["agent_context"]["model"]["used_for_alerts"] is not False):
            raise RuntimeError(f"{channel}: synthetic forecast verification failed: {m}")
        print(f"{channel}: PASS, forecast={m['value']:.3f}, "
              f"MAE={m['mae']:.6f}, persistence={m['baseline_mae']:.3f}", flush=True)
    constant = signals["battery_voltage_v"]["ml_shadow"]
    if constant["status"] != "baseline_not_beaten" or "value" in constant:
        raise RuntimeError("Constant signal should withhold a forecast")
    print("battery_voltage_v: PASS, constant-signal forecast withheld", flush=True)
    if any(g["advisories"] for g in asset["agent_summary"]["components"]):
        raise RuntimeError("Unconfigured synthetic fixture must not create advisories")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8513)
    a = p.parse_args()
    token = os.environ.get("HEALTHCAR_PILOT_TOKEN")
    if not token:
        p.error("Run from the authenticated bench launcher")
    url = f"http://127.0.0.1:{a.port}"
    alias = "adaptive-demo-" + uuid4().hex[:8]
    for msg in frames(alias, time.time()):
        req = Request(url+"/api/telemetry", data=json.dumps(msg).encode(),
                      headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
        with urlopen(req, timeout=10) as response:
            if not json.load(response)["stored"]:
                raise RuntimeError("Fixture sample not stored")
    with urlopen(url+"/api/state", timeout=30) as response:
        state = json.load(response)
    asset = next(x for x in state["assets"] if x["asset"] == alias and x["mode"] == "bench")
    verify(asset)
    print(f"ADAPTIVE ML API PASS (synthetic only): {alias}", flush=True)
    print("Choose this simulation source in Service Mode / Prediction & Agent.", flush=True)

if __name__ == "__main__":
    main()
