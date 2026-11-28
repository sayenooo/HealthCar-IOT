"""Replay reported charging starts and outcome availability as separate events."""
import io
import json
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile
from iot.core import require
from iot.grid_sensors import manifest
from iot.packages import VerifiedArchive

ROOT=Path(__file__).resolve().parents[1]
SOURCE="session_risk"
PATH="data/transactions_source/Dataset.zip"
BASIS="source_local_timestamp_timezone_unconfirmed"
REPRESENTATION="reported_charging_session_events"
FIELDS=()
CAT=("Charging Post ID","Location Information","District Name")
FLAGS=("is_full_charge","is_user_stop","is_nonsystem_fault","is_system_issue","is_EV_fault","is_other_fault")

def protocol(root=ROOT):
    return json.loads((Path(root)/"components/charging/session_risk_protocol.json").read_text())

def event_order(msg):
    c=msg["context"]
    return (msg["source_clock"],0 if c["kind"]=="start" else 1,c["row_id"])

def session_records(archive,root=ROOT):
    import pandas as pd
    m=manifest("charging",root)
    binding=m["session_source"]
    p=protocol(root)
    digest=m["files_sha256"][PATH]
    with VerifiedArchive("charging",archive,root) as package:
        raw=package.read(PATH,digest)
    with ZipFile(io.BytesIO(raw)) as inner, inner.open("Dataset/Charging_Data.csv") as csv:
        frame=pd.read_csv(csv,encoding="gb18030",usecols=["Start Time","End Time",*CAT,*FLAGS])
    require(len(frame)==binding["row_count"],"session inventory mismatch")
    frame["row_id"]=range(len(frame))
    for old,new in (("Start Time","start"),("End Time","end")):
        frame[new]=pd.to_datetime(frame[old].str.replace("\\t","",regex=False).str.strip(),errors="coerce")
    for col in CAT:
        frame[col]=frame[col].astype(str).str.replace("\\t","",regex=False).str.strip()
    require(frame[list(FLAGS)].isin([0,1]).all().all() and frame[list(FLAGS)].sum(axis=1).eq(1).all(),"invalid source outcomes")
    frame=frame[frame.start.notna()&frame.end.notna()&frame.end.gt(frame.start)].copy()
    require(len(frame)==441072 and set(frame[CAT[0]])==set(binding["posts"]),"valid session inventory mismatch")
    target_time=frame.start+pd.Timedelta(minutes=30)
    # Retrospective cohort membership uses the frozen original evaluation mask.
    # Neither the mask's future information nor the current outcome enters start features.
    eligible=(frame.start.ge(p["calibration_end"])&frame.start.lt(p["test_end"])&
              pd.concat([frame.end,target_time],axis=1).min(axis=1).lt(p["test_end"])&
              target_time.le(frame.end.max()))
    require(int(eligible.sum())==155841,"test cohort inventory mismatch")
    frame["eligible"]=eligible
    for post,group in frame.groupby(CAT[0],sort=True):
        events=[]
        for row in group.to_dict("records"):
            rid=int(row["row_id"])
            start=row["start"].isoformat()
            end=row["end"].isoformat()
            base=dict(row_id=rid,post_id=post,start=start)
            if row["eligible"]:
                events.append((start,0,rid,dict(base,kind="start",categories={k:row[k] for k in CAT})))
            events.append((end,1,rid,dict(base,kind="completion",end=end,reported_at=end,flags={k:int(row[k]) for k in FLAGS})))
        for seq,(clock,_,rid,context) in enumerate(sorted(events,key=lambda x:x[:3]),1):
            yield dict(schema_version="healthcar.iot.measurement.v1",component="charging",source=SOURCE,
                asset_id="CN_figshare28182251_post_"+post,stream_id=SOURCE+"_"+post,
                sequence=seq,source_clock=clock,clock_basis=BASIS,representation=REPRESENTATION,
                measurements={},context=context,provenance=dict(path=PATH,sha256=digest,line=rid+2))

def validate_session(msg):
    m=manifest("charging")
    binding=m["session_source"]
    c=msg["context"]
    require(isinstance(c,dict) and c.get("kind") in {"start","completion"},"invalid session kind")
    base={"row_id","post_id","start","kind"}
    require(set(c)==base|({"categories"} if c["kind"]=="start" else {"end","reported_at","flags"}),"invalid session event fields")
    post=c["post_id"]
    require(isinstance(post,str) and post in binding["posts"] and msg["asset_id"]=="CN_figshare28182251_post_"+post and msg["stream_id"]==SOURCE+"_"+post,"session identity mismatch")
    rid=c["row_id"]
    require(type(rid) is int and 0<=rid<binding["row_count"] and msg["provenance"]["line"]==rid+2 and msg["provenance"]["sha256"]==m["files_sha256"][PATH],"session provenance mismatch")
    require(msg["measurements"]=={},"unexpected session measurement channels")
    def timestamp(value):
        require(isinstance(value,str),"invalid session timestamp")
        t=datetime.fromisoformat(value)
        require(t.tzinfo is None and t.isoformat()==value,"invalid source-local timestamp")
        return t
    start=timestamp(c["start"])
    clock=timestamp(msg["source_clock"])
    require(datetime.fromisoformat(binding["start"])<=start<=clock<=datetime.fromisoformat(binding["end"]),"session outside pinned period")
    if c["kind"]=="start":
        p=protocol()
        categories=c["categories"]
        require(clock==start and datetime.fromisoformat(p["calibration_end"])<=start<datetime.fromisoformat(p["test_end"]),"invalid test start")
        require(isinstance(categories,dict) and set(categories)==set(CAT) and categories[CAT[0]]==post and all(isinstance(x,str) and x.strip() for x in categories.values()),"invalid start categories")
    else:
        flags=c["flags"]
        require(start<timestamp(c["end"])==timestamp(c["reported_at"])==clock,"invalid report availability")
        require(isinstance(flags,dict) and set(flags)==set(FLAGS) and all(type(x) is int and x in (0,1) for x in flags.values()) and sum(flags.values())==1,"invalid completion flags")

def apply_event(runtime,msg):
    """Only a confirmed start issues inference. Completions never issue results."""
    c=msg["context"]
    row=dict(row_id=c["row_id"],source_id="Figshare28182251v3:row_"+str(c["row_id"]),start=c["start"])
    if c["kind"]=="completion":
        runtime.record_completion(dict(row,**{CAT[0]:c["post_id"]},end=c["end"],reported_at=c["reported_at"],**c["flags"]))
        return []
    # The exact-source index and contiguous sequence prove that the prior
    # source prefix has been consumed; equal-time completions follow starts.
    runtime.confirm_history_through(c["start"])
    return [runtime.step(dict(row,**c["categories"]))]
