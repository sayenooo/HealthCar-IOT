"""Hash-pinned Thermal and Charging measurement grids (no inference or labels)."""
import io
import json
import math
from functools import lru_cache
from pathlib import Path
from datetime import datetime
from iot.core import require
from iot.packages import VerifiedArchive

ROOT=Path(__file__).resolve().parents[1]
THERMAL_CHANNELS=("temp","stator","speed","ambient","aux")
CHARGING_CHANNELS=("current","voltage","status","temperature","soc")
GRID_SOURCES={
    "thermal_grid":("thermal","data/processed/thermal_grid_10s.parquet","source_timestamp_timezone_unspecified","causal_10s_snapshot",tuple(k for c in THERMAL_CHANNELS for k in (c,c+"_age_s"))),
    "charging_grid":("charging","data/processed/charging_grid_100ms.parquet","seconds_since_individual_recording_start","released_100ms_snapshot",tuple(k for c in CHARGING_CHANNELS for k in (c,c+"_age_s",c+"_source_s"))),
}

@lru_cache(maxsize=8)
def manifest(component,root=ROOT):
    return json.loads((Path(root)/"components"/component/"reference/runtime_sources.json").read_text())

def clock_text(value):
    import pandas as pd
    return None if pd.isna(value) else pd.Timestamp(value).isoformat()

def scalar(value):
    import pandas as pd
    if pd.isna(value):
        return None
    val=float(value)
    # Infinity in source age fields denotes missing measurement; retain explicit null.
    return val if math.isfinite(val) else None

def decode(source,raw):
    import pandas as pd
    try:
        frame=pd.read_parquet(io.BytesIO(raw))
    except ImportError:
        if source=="thermal_grid":
            from scripts.read_pinned_thermal_grid import decode_pinned_grid
        else:
            from scripts.read_pinned_charging_grid import decode_pinned_grid
        frame=decode_pinned_grid(raw)
    if source=="thermal_grid":
        from scripts.read_pinned_thermal_grid import original_source_timestamp
        frame["ambient_source_time"]=original_source_timestamp("ambient_source_time",frame["ambient_source_time"])
    return frame

def grid_records(source,archive,root=ROOT):
    component,path,basis,representation,fields=GRID_SOURCES[source]
    m=manifest(component,root)
    digest=m["files_sha256"][path]
    with VerifiedArchive(component,archive,root) as package:
        raw=package.read(path,digest)
    frame=decode(source,raw)
    frame=frame.assign(original_row=range(1,len(frame)+1))
    if source=="thermal_grid":
        require(len(frame)==90579 and frame.session_id.nunique()==1683,"Thermal grid inventory mismatch")
        frame=frame.sort_values(["session_id","time"])
    else:
        require(len(frame)==237582 and frame.trial_id.nunique()==313,"Charging grid inventory mismatch")
        frame=frame[frame.trial_id.isin(m["trials"])].sort_values(["trial_id","time_s"])
        require(frame.trial_id.nunique()==238,"Charging retained trial inventory mismatch")
    counters,previous={},{}
    for row in frame.to_dict("records"):
        if source=="thermal_grid":
            session=row["session_id"]
            asset=row["asset_id"]
            clock=clock_text(row["time"])
            context={"session_id":session,**{c+"_source_time":clock_text(row[c+"_source_time"]) for c in THERMAL_CHANNELS}}
        else:
            session=row["trial_id"]
            asset="OSF94gkc_trial_"+session
            clock=scalar(row["time_s"])
            context={"trial_id":session,"source_id":"OSF94gkc:"+m["trials"][session]["sha256"]}
        require(clock is not None and (session not in previous or clock>previous[session]),"grid chronology mismatch")
        previous[session]=clock
        counters[session]=counters.get(session,0)+1
        msg=dict(schema_version="healthcar.iot.measurement.v1",component=component,source=source,asset_id=asset,
                 stream_id=source+"_"+session,sequence=counters[session],source_clock=clock,clock_basis=basis,
                 representation=representation,measurements={f:scalar(row[f]) for f in fields},context=context,
                 provenance=dict(path=path,sha256=digest,line=int(row["original_row"])+1))
        validate_grid(msg)
        yield msg

def validate_grid(msg):
    source=msg["source"]
    component,path,_,_,fields=GRID_SOURCES[source]
    m=manifest(component)
    ctx=msg["context"]
    v=msg["measurements"]
    require(isinstance(v,dict) and set(v)==set(fields) and all(x is None or (type(x) in (int,float) and math.isfinite(x)) for x in v.values()),"invalid grid channels")
    require(msg["provenance"]["sha256"]==m["files_sha256"][path],"unpinned grid")
    clock=msg["source_clock"]
    if source=="thermal_grid":
        require(isinstance(ctx,dict) and set(ctx)=={"session_id",*(c+"_source_time" for c in THERMAL_CHANNELS)},"invalid thermal context")
        session=ctx["session_id"]
        require(isinstance(session,str) and session in m["sessions"] and session.startswith(msg["asset_id"]+"_"),"unknown thermal session")
        require(msg["stream_id"]==source+"_"+session,"thermal stream mismatch")
        require(isinstance(clock,str),"invalid thermal clock")
        t=datetime.fromisoformat(clock)
        first,last=map(datetime.fromisoformat,m["sessions"][session][1:])
        require(t.tzinfo is None and first<=t<=last and t.microsecond==0 and t.second%10==0,"thermal clock outside pinned grid")
        for channel in THERMAL_CHANNELS:
            raw=ctx[channel+"_source_time"]
            if raw is not None:
                require(isinstance(raw,str) and datetime.fromisoformat(raw).tzinfo is None,"invalid source timestamp")
    else:
        require(isinstance(ctx,dict) and set(ctx)=={"trial_id","source_id"},"invalid charging context")
        trial=ctx["trial_id"]
        require(isinstance(trial,str) and trial in m["trials"],"unknown charging trial")
        binding=m["trials"][trial]
        require(msg["asset_id"]=="OSF94gkc_trial_"+trial and msg["stream_id"]==source+"_"+trial and ctx["source_id"]=="OSF94gkc:"+binding["sha256"],"charging identity mismatch")
        require(type(clock) in (int,float) and math.isfinite(clock) and binding["first_snapshot"]-1e-9<=clock<=binding["last_snapshot"]+1e-9 and abs(clock*10-round(clock*10))<=1e-6,"invalid charging grid clock")
