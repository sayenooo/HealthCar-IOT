"""Read-only diagnosis of an already persisted Charging Session Risk prefix.

Never changes measurements, results, reference data, or model thresholds.
"""
import argparse
from contextlib import closing
import io
import json
import math
from pathlib import Path
import sqlite3
from iot.inference import FrozenModels
from iot.session_sensors import apply_event
from iot.validate_inference import references, result_key
from iot.core import require

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True,type=Path)
    p.add_argument("--archive",required=True,type=Path)
    args=p.parse_args()
    require(args.db.is_file(),"database missing")
    import pandas as pd
    import numpy as np
    with closing(sqlite3.connect(args.db.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        rows=db.execute("SELECT * FROM iot_inference ORDER BY rowid").fetchall()
        require(bool(rows),"no inference rows")
        ids={x["run_id"] for x in rows}
        require(len(ids)==1,"expected a single-source acceptance database")
        run=next(iter(ids))
        results=[json.loads(x["result_json"]) for x in rows]
        refs=references("session_risk",args.archive,{result_key(r,"session_risk") for r in results})
        mismatches=[]
        for row,actual in zip(rows,results):
            key=result_key(actual,"session_risk")
            require(key in refs,"missing reference for "+str(key))
            a,b=actual["prediction"]["value"],refs[key]["prediction"]["value"]
            if not math.isclose(a,b,rel_tol=0,abs_tol=1e-9):
                mismatches.append((row,actual,refs[key]))
        print(json.dumps(dict(received=db.execute("SELECT COUNT(*) FROM iot_measurements WHERE run_id=?",(run,)).fetchone()[0],
                              results=len(rows),numeric_mismatches=len(mismatches),
                              max_absolute_difference=max((abs(a["prediction"]["value"]-b["prediction"]["value"]) for _,a,b in mismatches),default=0),
                              first_mismatches=[dict(stream=x["stream_id"],sequence=x["sequence"],source_id=a["identity"]["source_id"],actual=a["prediction"]["value"],reference=b["prediction"]["value"]) for x,a,b in mismatches[:5]]),indent=2),flush=True)
        if not mismatches:
            return
        row,actual,ref=mismatches[0]
        inputs=db.execute("SELECT payload FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence<=? ORDER BY sequence",(run,row["stream_id"],row["sequence"])).fetchall()
        require(len(inputs)==row["sequence"],"incomplete diagnostic input prefix")
        with FrozenModels("session_risk",args.archive) as models:
            from charging_runtime import NUM,CAT,stamp
            for i,x in enumerate(inputs):
                msg=json.loads(x["payload"])
                runtime=models.runtime(msg)
                if i==len(inputs)-1:
                    require(msg["context"]["kind"]=="start","mismatch must be on a start")
                    ctx=msg["context"]
                    rid=ctx["row_id"]
                    current=dict(ctx["categories"],row_id=rid,start=ctx["start"],source_id="Figshare28182251v3:row_"+str(rid))
                    features=runtime._features_at(stamp(ctx["start"]),current)
                    path="results/session_risk/session_features.parquet"
                    frame=pd.read_parquet(io.BytesIO(models.package.read(path,models.hashes[path])))
                    selected=frame[frame.row_id==rid]
                    require(len(selected)==1,"missing or duplicate pinned feature row")
                    reference=selected.iloc[0]
                    values={}
                    for k in [*NUM,*CAT,"history_max_end_ns"]:
                        a,b=features[k],reference[k]
                        if isinstance(a,(int,float,np.number)):
                            equal=math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-12) if k!="history_max_end_ns" else int(a)==int(b)
                        else:
                            equal=a==b
                        if not equal:
                            values[k]=dict(actual=a.item() if isinstance(a,np.generic) else a,reference=b.item() if isinstance(b,np.generic) else b)
                    calculated=float(runtime._probabilities(pd.DataFrame([features]))[0])
                    original_features=float(runtime._probabilities(selected[NUM+CAT])[0])
                    fresh=apply_event(runtime,msg)[0]
                    print(json.dumps(dict(row_id=rid,stream=row["stream_id"],sequence=row["sequence"],source_clock=ctx["start"],
                        completed_before_start=len(runtime._completed),feature_mismatches=values,
                        probability_from_current_features=calculated,probability_from_pinned_features=original_features,
                        fresh_runtime_probability=fresh["prediction"]["value"],
                        persisted_probability=actual["prediction"]["value"],archived_probability=ref["prediction"]["value"]),indent=2,ensure_ascii=False),flush=True)
                else:
                    apply_event(runtime,msg)

if __name__=="__main__":
    main()
