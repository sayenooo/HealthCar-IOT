"""Bounded, source-scoped queries for the unified research dashboard."""
import json

COMPONENTS=("battery","motor","inverter","thermal","charging")
FRESH="frozen_model_inference_on_historical_measurements"
ARCHIVED="saved_result_playback"
LIMIT=300

def result_table(mode):
    if mode==FRESH:
        return "iot_inference","json_extract(result_json,'$.identity.component')","computed_at"
    if mode==ARCHIVED:
        return "iot_events","component","received_at"
    raise ValueError("unknown evidence mode")

def overview(db,mode):
    table,component,_=result_table(mode)
    out={c:dict(measurements=0,results=0,available=0,notifications=0,open_episodes=0) for c in COMPONENTS}
    if mode==FRESH:
        for row in db.execute("SELECT json_extract(payload,'$.component') AS component,COUNT(*) AS n FROM iot_measurements GROUP BY 1"):
            out[row["component"]]["measurements"]=row["n"]
    for row in db.execute(f"""SELECT {component} AS component, COUNT(*) AS n,
             SUM(json_extract(result_json,'$.status')='available') AS available,
             SUM(json_extract(result_json,'$.decision.notification')=1) AS notifications FROM {table} GROUP BY 1"""):
        out[row["component"]].update(results=row["n"],available=row["available"],notifications=row["notifications"])
    for row in db.execute("""SELECT json_extract(identity_json,'$.component') AS component,COUNT(*) AS n
             FROM iot_advisory_state WHERE mode=? AND json_extract(state_json,'$.episode_start') IS NOT NULL GROUP BY 1""",(mode,)):
        out[row["component"]]["open_episodes"]=row["n"]
    return out

def streams(db,mode,selected):
    table,component,clock=result_table(mode)
    out={}
    if mode==FRESH:
        for row in db.execute("""SELECT run_id,stream_id,COUNT(*) AS n,MAX(received_at) AS stamp
            FROM iot_measurements WHERE json_extract(payload,'$.component')=? GROUP BY run_id,stream_id""",(selected,)):
            out[(row["run_id"],row["stream_id"])]=dict(measurements=row["n"],results=0,stamp=row["stamp"])
    for row in db.execute(f"""SELECT run_id,stream_id,COUNT(*) AS n,MAX({clock}) AS stamp
            FROM {table} WHERE {component}=? GROUP BY run_id,stream_id""",(selected,)):
        item=out.setdefault((row["run_id"],row["stream_id"]),dict(measurements=0,results=0,stamp=row["stamp"]))
        item["results"]=row["n"]
        item["stamp"]=max(item["stamp"],row["stamp"])
    return dict(sorted(out.items(),key=lambda x:(x[1]["stamp"],x[0]),reverse=True))

def measurement_rows(db,mode,run,stream):
    if mode!=FRESH:
        return []
    rows=db.execute("SELECT payload FROM iot_measurements WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT ?",(run,stream,LIMIT)).fetchall()
    return [json.loads(r["payload"]) for r in reversed(rows)]

def task_options(db,mode,run,stream):
    table,_,_=result_table(mode)
    return [(r["task"],r["horizon"]) for r in db.execute(f"SELECT DISTINCT task,horizon FROM {table} WHERE run_id=? AND stream_id=? ORDER BY task,horizon",(run,stream))]

def result_rows(db,mode,run,stream,task,horizon):
    table,_,clock=result_table(mode)
    rows=db.execute(f"SELECT sequence,result_json,decision_json,{clock} AS recorded_at FROM {table} WHERE run_id=? AND stream_id=? AND task=? AND horizon=? ORDER BY sequence DESC LIMIT ?",(run,stream,task,horizon,LIMIT)).fetchall()
    return [dict(sequence=r["sequence"],result=json.loads(r["result_json"]),agent=json.loads(r["decision_json"]),recorded_at=r["recorded_at"]) for r in reversed(rows)]

def advisories(db,mode,run,stream,task,horizon):
    key=(mode,run,stream,task,horizon)
    where="mode=? AND run_id=? AND stream_id=? AND task=? AND horizon=?"
    state=db.execute("SELECT state_json,last_sequence FROM iot_advisory_state WHERE "+where,key).fetchone()
    rows=db.execute("SELECT sequence,transition,status,source_clock,detail_json FROM iot_advisory_log WHERE "+where+" ORDER BY sequence DESC LIMIT 100",key).fetchall()
    return (dict(state=json.loads(state["state_json"]),sequence=state["last_sequence"]) if state else None,
            [dict(sequence=r["sequence"],transition=r["transition"],status=r["status"],source_clock=json.loads(r["source_clock"]),detail=json.loads(r["detail_json"])) for r in rows])

def chart_rows(rows):
    """Keep nulls and scope; forecast values are at issue sequence, not future truth."""
    points=[]
    for row in rows:
        r=row["result"]
        value=r["prediction"]["value"]
        observed=r["observation"]["value"]
        interval=r["prediction"]["interval"] or {}
        points.append(dict(sequence=row["sequence"],source_time=r["timing"]["as_of"],
                    observed=observed if type(observed) in (int,float) else None,
                    prediction=value if type(value) in (int,float) else None,
                    lower=interval.get("lower"),upper=interval.get("upper"),status=r["status"]))
    return points
