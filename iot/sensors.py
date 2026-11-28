"""Replay repository-tracked historical measurement windows, not model outputs."""
import argparse
import csv
import hashlib
import io
import math
from pathlib import Path
import threading
import time
import uuid
from iot.core import encode, utcnow, require

ROOT = Path(__file__).resolve().parents[1]
TOPIC = "healthcar/v1/measurements/battery"
SCHEMA = "healthcar.iot.measurement.v1"
BMW_FIELDS = ("current_a","soc_pct","battery_temp_c","ambient_temp_c","speed_kmh","accel_mps2","voltage_v")
SOURCES = {
    "bmw": ("components/battery/data/processed/bmw_battery_10s.csv","trip_elapsed_seconds","completed_10s_window",BMW_FIELDS),
    "nasa": ("components/battery/data/processed/nasa_capacity.csv","recorded_discharge_cycle","laboratory_capacity_measurement",("capacity_ah",)),
}

def number(raw):
    value = float(raw)
    require(math.isfinite(value),"nonfinite measurement")
    return value

def records(source, root=ROOT):
    relative,basis,representation,fields = SOURCES[source]
    raw = (root/relative).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    counters, previous = {},{}
    for line,row in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8"))),2):
        if source == "bmw":
            asset,stream = row["asset_id"],row["trip_id"]
            clock = number(row["window_end_s"])
            require(number(row["sample_count"]) == 100 and math.isclose(number(row["available_time_s"]),clock-.1,abs_tol=1e-7),"incomplete source window")
        else:
            asset = stream = row["battery_id"]
            clock = number(row["discharge_index"])
            require(clock.is_integer() and clock>=1,"invalid discharge cycle")
        require(bool(asset) and bool(stream) and clock>previous.get(stream,-1),"invalid or reversed source clock")
        previous[stream]=clock
        counters[stream]=counters.get(stream,0)+1
        measurements={field:number(row[field]) for field in fields}
        yield dict(schema_version=SCHEMA,component="battery",source=source,asset_id=asset,
                   stream_id=source+"_"+stream,sequence=counters[stream],source_clock=clock,
                   clock_basis=basis,representation=representation,measurements=measurements,
                   provenance=dict(path=relative,sha256=digest,line=line))

def main():
    import paho.mqtt.client as mqtt
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=sorted(SOURCES),default="bmw")
    p.add_argument("--host",default="127.0.0.1")
    p.add_argument("--port",type=int,default=1883)
    p.add_argument("--delay",type=float,default=.1)
    p.add_argument("--limit",type=int)
    args=p.parse_args()
    if args.delay<0 or (args.limit is not None and args.limit<1):
        p.error("invalid delay or limit")
    rows=list(records(args.source))
    if args.limit:
        rows=rows[:args.limit]
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    ready=threading.Event()
    def on_connect(client,userdata,flags,reason,properties):
        if not reason.is_failure:
            ready.set()
    client.on_connect=on_connect
    client.connect(args.host,args.port,30)
    client.loop_start()
    run_id=uuid.uuid4().hex
    try:
        if not ready.wait(10):
            raise RuntimeError("broker connection not acknowledged")
        for row in rows:
            msg=dict(row,run_id=run_id,published_at=utcnow())
            info=client.publish(TOPIC,encode(msg),qos=1,retain=False)
            info.wait_for_publish(timeout=10)
            if not info.is_published():
                raise RuntimeError("publish not acknowledged")
            time.sleep(args.delay)
        print(f"Published {len(rows)} source measurements; run_id={run_id}")
    finally:
        client.disconnect()
        client.loop_stop()

if __name__=="__main__":
    main()
