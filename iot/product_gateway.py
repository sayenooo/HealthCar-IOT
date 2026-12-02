"""Read-only JSON-lines bridge for an authorized external telemetry exporter.

No CAN/OBD commands. One configured source, explicit units and scaling.
Bench input stays bench. Gateway input requires a separately supplied mapping.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen
from iot.vehicle_pilot import CHANNELS, ID, finite, validate

def load_mapping(doc):
    if not isinstance(doc,dict) or set(doc)!={"asset","mode","signals"}:
        raise ValueError("Expected asset, mode, signals")
    asset,mode=doc["asset"],doc["mode"]
    if not isinstance(asset,str) or not ID.fullmatch(asset) or mode not in ("bench","gateway"):
        raise ValueError("Invalid asset or mode")
    rules=doc["signals"]
    if not isinstance(rules,dict) or not rules:
        raise ValueError("Empty signal mapping")
    for target,rule in rules.items():
        if target not in CHANNELS or target.startswith("research_"):
            raise ValueError("Unsupported channel: "+target)
        if not isinstance(rule,dict) or set(rule)!={"field","input_unit","scale","offset"}:
            raise ValueError("Mapping requires field, input_unit, scale, offset")
        if not isinstance(rule["field"],str) or not rule["field"] or not isinstance(rule["input_unit"],str) or not rule["input_unit"]:
            raise ValueError("Missing field or unit")
        if not finite(rule["scale"]) or rule["scale"]==0 or not finite(rule["offset"]):
            raise ValueError("Invalid conversion")
    return doc

def normalize(mapping,record):
    if not isinstance(record,dict) or set(record)!={"seq","timestamp","measurements"}:
        raise ValueError("Expected seq, UTC Unix timestamp, measurements")
    raw=record["measurements"]
    if not isinstance(raw,dict):
        raise ValueError("Invalid measurements")
    signals={}
    for target,rule in mapping["signals"].items():
        if rule["field"] not in raw:
            continue
        item=raw[rule["field"]]
        if not isinstance(item,dict) or set(item)!={"value","unit"} or item["unit"]!=rule["input_unit"] or not finite(item["value"]):
            raise ValueError("Invalid measurement or unexpected unit: "+rule["field"])
        signals[target]=item["value"]*rule["scale"]+rule["offset"]
    return validate(dict(asset=mapping["asset"],mode=mapping["mode"],seq=record["seq"],
                         timestamp=record["timestamp"],signals=signals))

def transmit(packet,port,token):
    req=Request(f"http://127.0.0.1:{port}/api/telemetry",
        data=json.dumps(packet,allow_nan=False).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    with urlopen(req,timeout=10) as response:
        result=json.load(response)
    if type(result.get("stored")) is not bool:
        raise RuntimeError("Unexpected server acknowledgement")
    return result["stored"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mapping",type=Path,required=True)
    p.add_argument("--port",type=int,default=8513)
    p.add_argument("--input",type=Path,help="JSONL file; otherwise stdin")
    a=p.parse_args()
    token=os.environ.get("HEALTHCAR_PILOT_TOKEN","")
    if len(token)<24: p.error("Set HEALTHCAR_PILOT_TOKEN in the local adapter environment")
    mapping=load_mapping(json.loads(a.mapping.read_text(encoding="utf-8-sig")))
    stream=a.input.open(encoding="utf-8-sig") if a.input else sys.stdin
    try:
        for line in stream:
            if not line.strip(): continue
            packet=normalize(mapping,json.loads(line))
            stored=transmit(packet,a.port,token)
            print(f"{packet['asset']} {packet['mode']} seq={packet['seq']} "+("stored" if stored else "duplicate"),flush=True)
    finally:
        if a.input: stream.close()

if __name__=="__main__":
    main()
