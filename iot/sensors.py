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
import sqlite3
import time
import uuid
from iot.core import encode, utcnow, require, ID
from iot.packages import VerifiedArchive, sha256
from iot.grid_sensors import GRID_SOURCES, grid_records
from iot import session_sensors as sessions

ROOT = Path(__file__).resolve().parents[1]
TOPIC_PREFIX = "healthcar/v1/measurements/"
TOPIC = TOPIC_PREFIX + "battery"
SCHEMA = "healthcar.iot.measurement.v1"
BMW_FIELDS = ("current_a","soc_pct","battery_temp_c","ambient_temp_c","speed_kmh","accel_mps2","voltage_v")
PADERBORN_FIELDS = tuple(f"{signal}_{stat}" for signal in ("phase_current_1","phase_current_2","vibration_1") for stat in ("centered_rms","kurtosis","crest_factor","band_0_1000_fraction","band_1000_5000_fraction","band_5000_20000_fraction")) + ("nominal_rpm","nominal_torque_nm","nominal_force_n")
PRONOSTIA_FIELDS = ("horizontal_centered_rms","vertical_centered_rms","horizontal_kurtosis","vertical_kurtosis","horizontal_crest_factor","vertical_crest_factor","rpm","force_n")
MOTOR_SOURCES = {"paderborn","pronostia"}
IGBT_FIELDS=("setting_supplyVoltage","setting_gateVoltage","setting_switchingFrequency","setting_dutyCycle","setting_highTemp","gate_q05","gate_q95","on_fraction","vce_on_median","epoch","setting_epoch","capture_index")
IGBT_PATH="results/modeling_cohort.csv"
SOURCES = {
    "igbt": (IGBT_PATH,"session_elapsed_seconds","audited_igbt_capture_features",IGBT_FIELDS),
    "paderborn": ("components/motor/results/full_ingestion/paderborn_features.csv.gz","source_measurement_datetime","completed_4s_record_features",PADERBORN_FIELDS),
    "pronostia": ("components/motor/results/full_ingestion/pronostia_features.csv.gz","test_elapsed_seconds","completed_vibration_record_features",PRONOSTIA_FIELDS),
    "bmw": ("components/battery/data/processed/bmw_battery_10s.csv","trip_elapsed_seconds","completed_10s_window",BMW_FIELDS),
    "nasa": ("components/battery/data/processed/nasa_capacity.csv","recorded_discharge_cycle","laboratory_capacity_measurement",("capacity_ah",)),
}

SOURCES.update({k:v[1:] for k,v in GRID_SOURCES.items()})
SOURCES[sessions.SOURCE]=(sessions.PATH,sessions.BASIS,sessions.REPRESENTATION,sessions.FIELDS)

def number(raw):
    value = float(raw)
    require(math.isfinite(value),"nonfinite measurement")
    return value

def component_for(source):
    if source==sessions.SOURCE:
        return "charging"
    if source in GRID_SOURCES:
        return GRID_SOURCES[source][0]
    return "inverter" if source=="igbt" else "motor" if source in MOTOR_SOURCES else "battery"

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
        stream=source+"_"+bearing+("_"+context["condition_id"] if source=="paderborn" else "")
        counters[stream]=counters.get(stream,0)+1
        yield dict(schema_version=SCHEMA,component="motor",source=source,asset_id=source.upper()+"_"+bearing,
                   stream_id=stream,sequence=counters[stream],source_clock=clock,
                   clock_basis=basis,representation=representation,measurements={f:number(row[f]) for f in fields},
                   context=context,provenance=dict(path=relative,sha256=digest,line=line))

def inverter_manifest(root=ROOT):
    return json.loads((Path(root)/"components/inverter/reference/runtime_sources.json").read_text())

def inverter_records(archive,root=ROOT):
    manifest=inverter_manifest(root)
    relative,basis,representation,fields=SOURCES["igbt"]
    with VerifiedArchive("inverter",archive,root) as package:
        raw=package.read(relative,manifest["files_sha256"][relative])
    sessions={x["session_id"]:x for x in manifest["sessions"]}
    rows=[]
    for line,row in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8"))),2):
        session=sessions[row["session_id"]]
        require(row["device_id"]==session["device_id"] and row["source_member"]==session["source_member"],"IGBT source identity mismatch")
        require(row["switching_capture"]=="True","unsupported capture")
        values={field:number(row[field]) for field in fields}
        require(values["capture_index"].is_integer() and values["capture_index"]>=0,"invalid capture index")
        clock=values["epoch"]-session["start_epoch"]
        require(clock>=0 and 0<=values["epoch"]-values["setting_epoch"]<=60,"invalid capture clocks")
        rows.append((row["session_id"],clock,line,row,values))
    previous,counters,seen={},{},set()
    for session_id,clock,line,row,values in sorted(rows,key=lambda r:r[:3]):
        require(clock>previous.get(session_id,-1),"non-increasing IGBT source clock")
        key=(session_id,values["capture_index"])
        require(key not in seen,"duplicate capture index")
        seen.add(key)
        previous[session_id]=clock
        counters[session_id]=counters.get(session_id,0)+1
        yield dict(schema_version=SCHEMA,component="inverter",source="igbt",asset_id="NASA_IGBT_"+row["device_id"],
                   stream_id="igbt_"+session_id.replace(" ","_"),sequence=counters[session_id],
                   source_clock=clock,clock_basis=basis,representation=representation,measurements=values,
                   context=dict(device_id=row["device_id"],session_id=session_id,source_member=row["source_member"],switching_capture=True),
                   provenance=dict(path=relative,sha256=sha256(raw),line=line))

def records(source, root=ROOT, archive=None):
    if source==sessions.SOURCE:
        require(archive is not None,"original Charging ZIP required")
        yield from sessions.session_records(archive,root)
        return
    if source in GRID_SOURCES:
        require(archive is not None,"original research ZIP required")
        yield from grid_records(source,archive,root)
        return
    if source=="igbt":
        require(archive is not None,"original Inverter ZIP required")
        yield from inverter_records(archive,root)
        return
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
            stream = row["battery_id"]
            asset = "NASA_LAB_"+stream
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

def wait_for_receipt(db_path,run_id,stream_id,sequence,timeout=30):
    """Acceptance-only backpressure: wait for the actual committed MQTT receipt."""
    deadline=time.monotonic()+timeout
    db=sqlite3.connect(str(db_path),timeout=5)
    try:
        while True:
            if db.execute("SELECT 1 FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence=?",(run_id,stream_id,sequence)).fetchone():
                return
            if time.monotonic()>=deadline:
                raise RuntimeError(f"MQTT receipt missing: run={run_id} stream={stream_id} sequence={sequence}; inspect subscriber.log")
            time.sleep(.02)
    finally:
        db.close()

def main():
    import paho.mqtt.client as mqtt
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=sorted(SOURCES),default="bmw")
    p.add_argument("--host",default="127.0.0.1")
    p.add_argument("--port",type=int,default=1883)
    p.add_argument("--delay",type=float,default=.1)
    p.add_argument("--limit",type=int)
    p.add_argument("--run-id",help="Explicit fresh run identifier for simultaneous course demo")
    p.add_argument("--archive",type=Path,help="Original hash-pinned ZIP for IGBT source")
    p.add_argument("--acceptance-db",type=Path,help="Validation only: wait for committed subscriber receipts every 50 messages")
    args=p.parse_args()
    if args.run_id is not None and not ID.fullmatch(args.run_id):
        p.error("invalid run ID")
    if args.acceptance_db is not None and not args.acceptance_db.is_file():
        p.error("acceptance database must already exist")
    if args.delay<0 or (args.limit is not None and args.limit<1):
        p.error("invalid delay or limit")
    from itertools import islice
    source_rows=records(args.source,archive=args.archive)
    rows=list(islice(source_rows,args.limit)) if args.limit else source_rows
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    ready=threading.Event()
    def on_connect(client,userdata,flags,reason,properties):
        if not reason.is_failure:
            ready.set()
    client.on_connect=on_connect
    client.connect(args.host,args.port,30)
    client.loop_start()
    run_id=args.run_id or uuid.uuid4().hex
    count=0
    try:
        if not ready.wait(10):
            raise RuntimeError("broker connection not acknowledged")
        for row in rows:
            msg=dict(row,run_id=run_id,published_at=utcnow())
            info=client.publish(TOPIC_PREFIX+row['component'],encode(msg),qos=1,retain=False)
            info.wait_for_publish(timeout=10)
            if not info.is_published():
                raise RuntimeError("publish not acknowledged")
            count+=1
            if args.acceptance_db is not None and count%50==0:
                wait_for_receipt(args.acceptance_db,run_id,row["stream_id"],row["sequence"])
            time.sleep(args.delay)
        if args.acceptance_db is not None and count:
            wait_for_receipt(args.acceptance_db,run_id,row["stream_id"],row["sequence"])
        print(f"Published {count} source measurements; run_id={run_id}")
    finally:
        client.disconnect()
        client.loop_stop()

if __name__=="__main__":
    main()
