"""Read-only federation of the eight source databases from a full acceptance run."""
from contextlib import ExitStack
import json
from pathlib import Path
import sqlite3
from iot import dashboard_data as data
from iot.run_acceptance import SOURCES,validate_summary
from iot.validate_inference import SPECS

class AcceptanceBundle:
    def __init__(self,directory):
        self.root=Path(directory).resolve()
        self.report=json.loads((self.root/"acceptance.json").read_text(encoding="utf-8-sig"))
        r=self.report
        if (r.get("status")!="passed" or r.get("validation_mode")!="full"
                or r.get("tracked_changes") is not False or not r.get("revision")
                or set(r.get("gates",{}))!=set(SOURCES)
                or not r.get("preflight") or not all(x.get("passed") is True for x in r["preflight"].values())):
            raise ValueError("A completed, clean full acceptance report is required.")
        self.by_run={}
        for source in SOURCES:
            gate=r["gates"][source]
            if not validate_summary(source,gate):
                raise ValueError("Invalid acceptance summary: "+source)
            run=gate.get("run_id")
            if not isinstance(run,str) or not run or run in self.by_run:
                raise ValueError("Missing or duplicate run ID")
            self.by_run[run]=source
            if not (self.root/source/"iot.sqlite3").is_file():
                raise FileNotFoundError("Missing source database: "+source)
        self.stack=ExitStack()
        self.connections={}

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.stack.close()

    def connection(self,run):
        source=self.by_run[run]
        if source not in self.connections:
            path=self.root/source/"iot.sqlite3"
            db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=10)
            self.stack.callback(db.close)
            db.row_factory=sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            gate=self.report["gates"][source]
            for table,key in (("iot_measurements","received"),("iot_inference","results")):
                count=db.execute(f"SELECT COUNT(*) FROM {table} WHERE run_id=?",(run,)).fetchone()[0]
                if count!=gate[key]:
                    raise ValueError("Database coverage differs from acceptance report: "+source+" "+table)
            self.connections[source]=db
        return self.connections[source]

    def overview(self):
        out={c:dict(measurements=0,results=0,available=0,notifications=0,open_episodes=0) for c in data.COMPONENTS}
        for run,source in self.by_run.items():
            gate=self.report["gates"][source]
            item=out[SPECS[source][0]]
            for name,key in (("measurements","received"),("results","results"),("available","available"),("notifications","notifications")):
                item[name]+=gate[key]
            db=self.connection(run)
            item["open_episodes"]+=db.execute(
                "SELECT COUNT(*) FROM iot_advisory_state WHERE mode=? AND run_id=? AND json_extract(state_json,'$.episode_start') IS NOT NULL",
                (data.FRESH,run)).fetchone()[0]
        return out

    def streams(self,component):
        out={}
        for run,source in self.by_run.items():
            if SPECS[source][0]!=component:
                continue
            db=self.connection(run)
            for row in db.execute("""SELECT stream_id,COUNT(*) AS n,MAX(received_at) AS stamp
                FROM iot_measurements WHERE run_id=? GROUP BY stream_id""",(run,)):
                out[(run,row["stream_id"])]=dict(measurements=row["n"],results=0,stamp=row["stamp"])
            for row in db.execute("""SELECT stream_id,COUNT(*) AS n,MAX(computed_at) AS stamp
                FROM iot_inference WHERE run_id=? GROUP BY stream_id""",(run,)):
                item=out.setdefault((run,row["stream_id"]),dict(measurements=0,results=0,stamp=row["stamp"]))
                item["results"]=row["n"]
                item["stamp"]=max(item["stamp"],row["stamp"])
        return dict(sorted(out.items(),key=lambda x:(x[1]["stamp"],x[0]),reverse=True))
