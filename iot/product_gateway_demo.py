"""Exercise the external JSONL adapter against the running product API.

All records are explicitly synthetic bench data, never gateway or vehicle data.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8513)
    a=p.parse_args()
    stamp=time.time()
    records=[]
    for i in range(1,4):
        records.append(dict(seq=i,timestamp=stamp-3+i,measurements={
            "soc_fraction":{"value":.50+i*.01,"unit":"fraction"},
            "pack_mv":{"value":374000,"unit":"mV"},
            "rotor_rpm":{"value":3200,"unit":"rpm"},
            "inverter_c":{"value":48,"unit":"degC"},
            "coolant_c":{"value":32+i,"unit":"degC"},
            "charge_a":{"value":0,"unit":"A"}}))
    payload="\n".join(json.dumps(r) for r in records)+"\n"
    subprocess.run([sys.executable,"-m","iot.product_gateway","--mapping",
        str(ROOT/"product_gateway_bench.json"),"--port",str(a.port)],
        input=payload,text=True,check=True)
    with urlopen(f"http://127.0.0.1:{a.port}/api/state",timeout=10) as r:
        state=json.load(r)
    asset=next(x for x in state["assets"] if x["asset"]=="external-adapter-demo" and x["mode"]=="bench")
    readings={s["channel"]:s for s in asset["signals"]}
    expected={"battery_soc_pct":53,"battery_voltage_v":374,"motor_rpm":3200,
              "inverter_temp_c":48,"coolant_temp_c":35,"charging_current_a":0}
    if asset["count"]!=3 or set(readings)!=set(expected) or any(
        abs(readings[k]["value"]-v)>1e-8 or readings[k]["stale"] for k,v in expected.items()):
        raise RuntimeError("External adapter verification failed")
    if any(s["assessment"]["status"]!="unconfigured" for s in readings.values()):
        raise RuntimeError("External bench unexpectedly inherited another source profile")
    print("EXTERNAL ADAPTER PASS (synthetic JSONL; five components; isolated source)",flush=True)

if __name__=="__main__":
    main()
