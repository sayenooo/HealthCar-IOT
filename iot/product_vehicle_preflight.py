"""Offline preflight for an authorized vehicle telemetry export.

Never transmits data, opens a vehicle bus, changes a database or claims a
physical vehicle is connected. Source identity and mapping are operator claims.
"""
import argparse
from collections import deque
import json
from pathlib import Path
from statistics import median
from iot.product_gateway import load_mapping, normalize
from iot.product_prediction import evaluate
from iot.vehicle_pilot import CHANNELS, COMPONENTS, now

def inspect(mapping, records, *, checked_at=None):
    mapping = load_mapping(mapping)
    checked_at = now() if checked_at is None else checked_at
    series = {k: deque(maxlen=120) for k in mapping["signals"]}
    counts = dict.fromkeys(series, 0)
    total = 0
    previous = None
    first = last = None
    sequence_gaps = 0
    for line_no, record in enumerate(records, 1):
        try:
            packet = normalize(mapping, record)
            seq, ts = packet["seq"], packet["timestamp"]
            if previous is not None:
                if seq <= previous[0] or ts <= previous[1]:
                    raise ValueError("Non-increasing sequence or source time")
                sequence_gaps += seq - previous[0] - 1
            previous = (seq, ts)
            if first is None:
                first = ts
            last = ts
            total += 1
            for k, v in packet["signals"].items():
                series[k].append((ts, v))
                counts[k] += 1
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Record {line_no}: {exc}") from exc
    if not total:
        raise ValueError("No telemetry records")
    signals = []
    for k, (component, label, unit, lo, hi) in CHANNELS.items():
        if k.startswith("research_"):
            continue
        pts = list(series.get(k, []))
        n = counts.get(k, 0)
        gaps = [b[0]-a[0] for a,b in zip(pts, pts[1:])]
        # Offline model check at the final recorded origin, NOT a current forecast.
        m = evaluate(pts, lo, hi, stale=False, mode=mapping["mode"]) if pts else {}
        signals.append(dict(channel=k, component=component, label=label, unit=unit,
            mapped=k in series, observed=n, missing_records=total-n,
            median_interval_seconds=median(gaps) if gaps else None,
            recent_max_interval_seconds=max(gaps) if gaps else None,
            seconds_since_last_record=round(checked_at-pts[-1][0],3) if pts else None,
            offline_shadow_status=m.get("status","not_observed"),
            offline_shadow_evidence={key:m[key] for key in
                ("sample_count","required_samples","evaluation_count","mae","baseline_mae") if key in m}))
    groups = [dict(component=c, mapped=sum(s["mapped"] for s in signals if s["component"]==c),
                   observed=sum(s["observed"]>0 for s in signals if s["component"]==c))
              for c in COMPONENTS]
    return dict(status="offline_input_contract_pass", source_mode=mapping["mode"],
                records=total, duration_seconds=last-first, sequence_gaps=sequence_gaps,
                latest_source_age_seconds=round(checked_at-last,3), components=groups,
                signals=signals, physical_vehicle_verified=False,
                fault_prediction_validated=False,
                scope="offline schema and recent shadow regression only; mapping and vehicle identity not independently verified")

def read_records(path):
    with path.open(encoding="utf-8-sig") as stream:
        for n, line in enumerate(stream,1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except ValueError as exc:
                raise ValueError(f"Invalid JSON on file line {n}") from exc

def demo():
    # Clearly synthetic, offline fixture. Never marked gateway.
    fields = {"battery_soc_pct":("soc","%",80,-.2),"motor_rpm":("rpm","rpm",2000,5),
              "inverter_temp_c":("inverter","°C",25,.2),"coolant_temp_c":("coolant","°C",20,.2),
              "charging_current_a":("current","A",10,.2)}
    mapping = dict(asset="offline-synthetic",mode="bench",signals={
        k:dict(field=f,input_unit=u,scale=1,offset=0) for k,(f,u,_,_) in fields.items()})
    end = now()-3600
    records = [dict(seq=i+1,timestamp=end-(39-i)*5,
                    measurements={f:dict(value=v+i*d,unit=u) for f,u,v,d in fields.values()})
               for i in range(40)]
    return mapping,records

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mapping",type=Path)
    p.add_argument("--input",type=Path)
    p.add_argument("--demo",action="store_true",help="Use clearly synthetic offline fixture")
    a=p.parse_args()
    if a.demo:
        if a.mapping or a.input: p.error("--demo cannot be combined with file input")
        mapping,records=demo()
    else:
        if not a.mapping or not a.input: p.error("Provide --mapping and --input, or --demo")
        mapping=json.loads(a.mapping.read_text(encoding="utf-8-sig"))
        records=read_records(a.input)
    print(json.dumps(inspect(mapping,records),indent=2,ensure_ascii=True,allow_nan=False))
    print("OFFLINE PREFLIGHT PASS (input contract only; not vehicle acceptance)")

if __name__=="__main__":
    main()
