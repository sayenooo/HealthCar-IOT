"""Replay repository-tracked historical measurement windows, not model outputs."""
import argparse
import csv
import hashlib
import gzip
import json
from datetime import datetime
import io
import math
from pathlib import Path
import threading
import time
import uuid
from iot.core import encode, utcnow, require

ROOT = Path(__file__).resolve().parents[1]
TOPIC_PREFIX = "healthcar/v1/measurements/"
TOPIC = TOPIC_PREFIX + "battery"
SCHEMA = "healthcar.iot.measurement.v1"
BMW_FIELDS = ("current_a","soc_pct","battery_temp_c","ambient_temp_c","speed_kmh","accel_mps2","voltage_v")
PADERBORN_FIELDS = tuple(f"{signal}_{stat}" for signal in ("phase_current_1","phase_current_2","vibration_1") for stat in ("centered_rms","kurtosis","crest_factor","band_0_1000_fraction","band_1000_5000_fraction","band_5000_20000_fraction")) + ("nominal_rpm","nominal_torque_nm","nominal_force_n")
PRONOSTIA_FIELDS = ("horizontal_centered_rms","vertical_centered_rms","horizontal_kurtosis","vertical_kurtosis","horizontal_crest_factor","vertical_crest_factor","rpm","force_n")
MOTOR_SOURCES = {"paderborn","pronostia"}
SOURCES = {
    "paderborn": ("components/motor/results/full_ingestion/paderborn_features.csv.gz","source_measurement_datetime","completed_4s_record_features",PADERBORN_FIELDS),
    "pronostia": ("components/motor/results/full_ingestion/pronostia_features.csv.gz","test_elapsed_seconds","completed_vibration_record_features",PRONOSTIA_FIELDS),
    "bmw": ("components/battery/data/processed/bmw_battery_10s.csv","trip_elapsed_seconds","completed_10s_window",BMW_FIELDS),
    "nasa": ("components/battery/data/processed/nasa_capacity.csv","recorded_discharge_cycle","laboratory_capacity_measurement",("capacity_ah",)),
}

def number(raw):
    value = float(raw)
    require(math.isfinite(value),"nonfinite measurement")
    return value

def component_for(source):
    return "motor" if source in MOTOR_SOURCES else "battery"

def motor_records(source, root=ROOT):
    relative,basis,representation,fields = SOURCES[source]
    raw = gzip.decompress((root/relative).read_bytes())
    digest = hashlib.sha256(raw).hexdigest()
    expected = json.loads((root/"components/motor/EVIDENCE_SHA256.json").read_text())
    original_path = relative.removeprefix("components/motor/").removesuffix(".gz")
    require(digest == expected[original_path], "motor source SHA-256 mismatch")
    rows = []
    for line,row in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8"))),2):
        bearing=row["bearing_id"]
        if source=="paderborn":
            clock=datetime.strptime(row["source_datetime"],"%d.%m.%Y %H:%M:%S").isoformat()
            context=dict(source_member=row["source_member"],condition_id=row["condition_id"],source_datetime=row["source_datetime"])
            member=row["source_member"]
        else:
            clock=number(row["elapsed_s"])
            require(clock>=0,"invalid elapsed time")
            context=dict(source_file=row["source_file"])
            member=row["source_file"]
        rows.append((bearing,clock,member,line,row,context))
    counters, previous, seen = {},{},set()
    for bearing,clock,member,line,row,context in sorted(rows,key=lambda r:r[:3]):
        require(bool(bearing) and bool(member) and (bearing,member) not in seen,"duplicate motor record")
        seen.add((bearing,member))
        if source=="pronostia":
            require(clock>previous.get(bearing,-1),"non-increasing motor clock")
        previous[bearing]=clock
        counters[bearing]=counters.get(bearing,0)+1
        yield dict(schema_version=SCHEMA,component="motor",source=source,asset_id=source.upper()+"_"+bearing,
                   stream_id=source+"_"+bearing,sequence=counters[bearing],source_clock=clock,
                   clock_basis=basis,representation=representation,measurements={f:number(row[f]) for f in fields},
                   context=context,provenance=dict(path=relative,sha256=digest,line=line))

def records(source, root=ROOT):
    if source in MOTOR_SOURCES:
        yield from motor_records(source, root)
        return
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
            info=client.publish(TOPIC_PREFIX+row['component'],encode(msg),qos=1,retain=False)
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
