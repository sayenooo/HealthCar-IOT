"""Send a synthetic bench scenario through the same authenticated telemetry API."""
import argparse
import json
import os
import time
from urllib.request import Request, urlopen

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8508)
    p.add_argument("--follow",action="store_true",help="Continue synthetic frames until Ctrl+C")
    p.add_argument("--start-seq",type=int,default=1)
    a=p.parse_args()
    if a.start_seq<1 or (a.start_seq!=1 and not a.follow): p.error("Invalid starting sequence")
    token=os.environ.get("HEALTHCAR_PILOT_TOKEN")
    if not token:
        p.error("Set HEALTHCAR_PILOT_TOKEN")
    end=time.time()
    n=a.start_seq-1
    while a.follow or n<7:
        n+=1
        phase=(n-1)%7+1
        if n>7: time.sleep(5)
        msg=dict(asset="bench-healthcar",mode="bench",seq=n,
                 timestamp=end-(7-n)*10 if n<=7 else time.time(),
                 signals=dict(battery_soc_pct=62-phase,battery_voltage_v=374,
                              battery_temp_c=30,motor_rpm=3200,
                              motor_temp_c=45,inverter_temp_c=48,
                              inverter_dc_voltage_v=374,
                              coolant_temp_c=29+phase,charging_current_a=0))
        req=Request(f"http://127.0.0.1:{a.port}/api/telemetry",
                    data=json.dumps(msg).encode(),
                    headers={"Content-Type":"application/json","Authorization":"Bearer "+token},
                    method="POST")
        with urlopen(req,timeout=10) as response:
            if not json.load(response)["stored"]:
                raise RuntimeError("Use a fresh bench database for each run")
        print(f"BENCH sample {n}",flush=True)
        if n<7: time.sleep(.25)
    print("Synthetic bench complete; no real vehicle connected.",flush=True)

if __name__=="__main__":
    main()
