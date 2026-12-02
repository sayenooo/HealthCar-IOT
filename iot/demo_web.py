"""Local, read-only presentation website for recorded HealthCar evidence.

Run from repository root: python -m iot.demo_web --run-dir course-live-...
No archive, broker, model execution or database mutation is required.
"""
import argparse
from collections import Counter
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

SOURCES = {"bmw":"Battery","nasa":"Battery","paderborn":"Motor","pronostia":"Motor",
           "igbt":"Inverter","thermal_grid":"Thermal","thermal":"Thermal",
           "charging_grid":"Charging","charging_current":"Charging","session_risk":"Charging",
           "charging_session_risk":"Charging"}
COMPONENTS = ("Battery","Motor","Inverter","Thermal","Charging")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def read_db(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db

def load_evidence(root, full_dir):
    summary = read_json(root/"course-summary.json")
    run = summary["run_id"]
    if summary["status"] not in ("manual_ready","course_prefix_passed"):
        raise ValueError("Select a successful recorded course run.")
    with closing(read_db(root/"course-receiver.sqlite3")) as db:
        rows = db.execute("SELECT event_id,stage,body,message_id FROM course_receipts WHERE run_id=? ORDER BY rowid",(run,)).fetchall()
        reviews = {r["action_id"]:dict(r) for r in db.execute("SELECT * FROM course_approvals WHERE run_id=?",(run,))}
    groups = {}
    for row in rows:
        body = json.loads(row["body"])
        groups.setdefault(row["event_id"],{}).setdefault(row["stage"],[]).append(
            {"payload":body["payload"],"message_id":row["message_id"]})
    counts = Counter(r["stage"] for r in rows)
    sender = root/"sender.log"
    ack_lines = set(sender.read_text(encoding="utf-8",errors="replace").splitlines()) if sender.exists() else set()
    events = []
    with closing(read_db(root/"iot.sqlite3")) as db:
        measurements = db.execute("SELECT COUNT(*) FROM iot_measurements WHERE run_id=?",(run,)).fetchone()[0]
        results = db.execute("SELECT COUNT(*) FROM iot_inference WHERE run_id=?",(run,)).fetchone()[0]
        for event_id, group in groups.items():
            if not all(group.get(s) for s in ("event","decision","action")):
                continue
            event = group["event"][0]["payload"]
            decision = group["decision"][0]["payload"]
            key = event["key"]
            result = event["result"]
            record = db.execute("SELECT payload FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence=?",
                                (run,key["stream_id"],key["sequence"])).fetchone()
            measurement = json.loads(record["payload"]) if record else {}
            requests = []
            for entry in group.get("approval_request",[]):
                proposal = entry["payload"]
                review = reviews.get(proposal["action_id"])
                stored = any(x["payload"].get("action_id")==proposal["action_id"] for x in group.get("approved_action",[]))
                requests.append({"id":proposal["action_id"],"risk":proposal["risk"],
                    "message":proposal["message"],"decision":review["decision"] if review else None,
                    "reason":review["reason"] if review else None,
                    "executed":bool(review and review["executed"] and stored),
                    "receipt":stored})
            action = group["action"][0]
            events.append({"id":event_id,"sequence":key["sequence"],"source":measurement.get("source","Paderborn"),
                "stream":key["stream_id"],"measurement":measurement.get("measurements",{}),
                "clock":measurement.get("source_clock"),"prediction":result["prediction"],
                "status":result["status"],"notification":bool(result["decision"]["notification"]),
                "model":result.get("model"),"agent":decision["decision"],
                "tools":decision["plan"]["tool_calls"],"action":action["payload"],
                "action_receipt":action["message_id"],
                "sender_ack":("ACK action "+action["message_id"]) in ack_lines,
                "requests":requests})
    if measurements!=summary["prefix"]["received"] or results!=summary["prefix"]["results"]:
        raise ValueError("Saved database counts do not match the course report.")
    if len(events)!=results:
        raise ValueError("Incomplete recorded event/decision/action evidence.")
    events.sort(key=lambda e:(not e["notification"],e["sequence"]))
    full = None
    report_path = full_dir/"acceptance.json"
    if report_path.is_file():
        report=read_json(report_path)
        gates=report.get("gates",{})
        if report.get("status")=="passed" and report.get("validation_mode")=="full" and len(gates)==8:
            totals={k:sum(g[k] for g in gates.values()) for k in ("received","results","notifications")}
            parts={c:0 for c in COMPONENTS}
            for source,g in gates.items():
                component=SOURCES.get(source)
                if component:
                    parts[component]+=g["results"]
            full={"totals":totals,"components":parts if sum(parts.values())==totals["results"] else None,
                  "gates":len(gates),"revision":report.get("revision","")}
    return {"run":run,"summary":summary,"measurements":measurements,"results":results,
            "counts":dict(counts),"events":events,"full":full}

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HealthCar | Demo</title><style>
:root{color-scheme:dark;--bg:#0b1422;--panel:#131f30;--line:#26374a;--muted:#a5b4c8;--ink:#f4f7fb;--accent:#53e0bb}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:19px 5vw;border-bottom:1px solid var(--line)}.brand{font-weight:800;font-size:26px;letter-spacing:-1.5px}.brand span{color:var(--accent)}.tag{font-size:12px;color:var(--accent);border:1px solid #315b59;padding:6px 11px;border-radius:30px}main{max-width:1250px;margin:auto;padding:30px 30px 45px}h1{font-size:clamp(32px,5vw,52px);letter-spacing:-2px;line-height:1.08;margin:12px 0}h2{font-size:25px;letter-spacing:-.7px;margin:0 0 12px}h3{margin:0 0 8px;font-size:17px}p{margin:7px 0;color:var(--muted)}.eyebrow{font-size:12px;letter-spacing:2px;color:var(--accent);font-weight:700}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:22px 0}.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:19px;min-width:0}.metric{font-size:clamp(25px,4vw,39px);font-weight:750;letter-spacing:-1px}.small{font-size:13px;color:var(--muted)}.steps{display:flex;gap:8px;overflow:auto;margin:24px 0 16px}.steps button{white-space:nowrap;flex:1}button,select{font:inherit;color:var(--ink);background:#19283b;border:1px solid var(--line);border-radius:10px;padding:11px 15px}button{cursor:pointer}button:hover{border-color:var(--accent)}button[aria-current=step],.primary{background:var(--accent);color:#07231e;font-weight:750;border-color:var(--accent)}button:disabled{opacity:.4;cursor:default}.controls{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:18px}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}.components{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-top:20px}.components .card{padding:13px}.ok{color:var(--accent)}.warn{color:#ffc579}.big{font-size:30px;font-weight:700;overflow-wrap:anywhere}.detail{overflow-wrap:anywhere}.log{font:12px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;color:#adbed2}details{margin-top:15px;border-top:1px solid var(--line);padding-top:12px}summary{cursor:pointer;color:var(--accent)}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:260px;overflow:auto}.listrow{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid var(--line);padding:9px 0}.foot{margin-top:20px;font-size:12px;color:var(--muted)}.hidden{display:none}select{max-width:100%}button:focus-visible,select:focus-visible{outline:2px solid var(--accent);outline-offset:3px}@media(max-width:700px){main{padding:18px}.grid,.row{grid-template-columns:1fr}.components{grid-template-columns:repeat(2,1fr)}header{padding:14px}.steps button{flex:none}}
</style></head><body><header><div class="brand">Health<span>Car</span>.</div><div class="tag">RECORDED RESEARCH DEMO</div></header>
<main><div class="eyebrow">EV HEALTH MONITORING · IoT + AI</div><h1>From sensor to decision.</h1><p>One traceable workflow. Historical laboratory data, not a live vehicle.</p>
<div id="loading" class="card">Loading local evidence...</div>
<div id="app" class="hidden"><nav id="steps" class="steps" aria-label="Demo stages"></nav><section id="panel" aria-live="polite"></section><div class="controls"><button id="prev">Back</button><span id="progress" class="small"></span><button id="next" class="primary">Start demo →</button></div><div class="foot">Read-only presentation · Recorded 30-event course run · No vehicle control · No new MQTT run or maintenance dispatch.</div></div></main>
<script>
const $=id=>document.getElementById(id);
const el=(tag,txt,cls)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=String(txt);if(cls)n.className=cls;return n};
const add=(parent,tag,txt,cls)=>{const n=el(tag,txt,cls);parent.append(n);return n};
const fmt=v=>v===null||v===undefined?"Not available":typeof v==="number"?v.toLocaleString("en-US",{maximumFractionDigits:5}):typeof v==="object"?JSON.stringify(v):String(v);
const card=(p,title,value,sub)=>{const c=add(p,"div",undefined,"card");add(c,"div",title,"small");add(c,"div",fmt(value),"metric");if(sub)add(c,"p",sub);return c};
const detail=(p,title,data)=>{const d=add(p,"details");add(d,"summary",title);add(d,"pre",JSON.stringify(data,null,2),"log")};
const title=(p,t,s)=>{add(p,"h2",t);add(p,"p",s)};
const list=(p,items)=>{for(const [k,v] of items){const r=add(p,"div",undefined,"listrow");add(r,"span",k,"small");add(r,"strong",fmt(v),"detail")}};
let data,stage=0,selected=0;
const names=["Overview","01 Sensor + MQTT","02 ML detection","03 AI agent","04 Human approval"];
function render(){
 const p=$("panel");p.replaceChildren();const nav=$("steps");nav.replaceChildren();
 names.forEach((name,i)=>{const b=add(nav,"button",name);if(i===stage)b.setAttribute("aria-current","step");b.onclick=()=>{stage=i;render()}});
 $("prev").disabled=stage===0;$("next").textContent=stage===0?"Start demo →":stage===4?"Restart demo":"Next →";$("progress").textContent=String(stage+1)+" / 5";
 const e=data.events[selected];
 if(stage===0){
  title(p,"System overview","Full historical acceptance and the selected recorded course run are separate evidence sets.");
  if(data.full){const g=add(p,"div",undefined,"grid");card(g,"Historical measurements",data.full.totals.received);card(g,"ML results",data.full.totals.results);card(g,"Source gates",data.full.gates+"/8","Software acceptance, not accuracy");const c=add(p,"div",undefined,"components");for(const n of ["Battery","Motor","Inverter","Thermal","Charging"]){const item=add(c,"div",undefined,"card");add(item,"h3",n);add(item,"div",data.full.components?fmt(data.full.components[n])+" results":"Research domain","small")}}
  const g=add(p,"div",undefined,"grid");card(g,"Demo measurements",data.measurements);card(g,"Model results",data.results);card(g,"Model notifications",data.events.filter(x=>x.notification).length);
  add(p,"p","Select Start demo to follow a real stored warning from measurement to decision and human review.");
 }else if(stage===1){
  title(p,"A measurement enters the system","Historical Paderborn bearing data was transmitted through the local MQTT broker.");
  const g=add(p,"div",undefined,"grid");card(g,"Source",e.source);card(g,"Record",e.sequence);card(g,"Stored event receipts",data.counts.event||0);
  const c=add(p,"div",undefined,"card");add(c,"h3","Choose a recorded event");const sel=add(c,"select");sel.setAttribute("aria-label","Recorded event");
  data.events.forEach((x,i)=>{const o=add(sel,"option","Record "+x.sequence+(x.notification?" · Warning":" · Monitoring"));o.value=String(i)});sel.value=String(selected);sel.onchange=()=>{selected=Number(sel.value);render()};
  list(c,[["Stream",e.stream],["MQTT namespace","healthcar/course/v1"],["Event ID",e.id.slice(0,16)]]);
  detail(c,"View actual sensor measurements",e.measurement);
 }else if(stage===2){
  title(p,"Machine learning evaluates the record","The frozen source-specific model produces a recorded laboratory bearing assessment.");
  const g=add(p,"div",undefined,"grid");card(g,"Model output",e.prediction.value);card(g,"Result status",e.status);card(g,"Notification",e.notification?"Warning":"No flag");
  const c=add(p,"div",undefined,"card");add(c,"h3","Evidence");list(c,[["Task",e.agent.evidence?.task||"Bearing classification"],["Source record",e.sequence],["Reference matches",data.summary.prefix.reference_matches]]);
  detail(c,"Model details",{model:e.model,prediction:e.prediction});
  add(p,"p","A matching reference is numerical reproduction, not a claim of perfect prediction accuracy.");
 }else if(stage===3){
  title(p,"AI agent turns evidence into advice","A deterministic contextual policy reads three tools, logs its reason and proposes an informational action.");
  const c=add(p,"div",undefined,"card");add(c,"div",e.agent.action.replaceAll("_"," "),"big "+(e.notification?"warn":"ok"));add(c,"p",e.agent.recommendation);list(c,[["Reason",e.agent.reason],["Recent records",e.agent.context?.window_records],["Action tool",e.action.tool],["Risk",e.action.risk],["Receiver receipt",e.action_receipt.slice(0,16)],["Sender ACK in log",e.sender_ack?"Recorded":"Not found in sender.log"]]);
  const g=add(p,"div",undefined,"grid");for(const t of e.tools){const c=add(g,"div",undefined,"card");add(c,"h3",t.tool.replaceAll("_"," "));add(c,"p","Recorded tool output");detail(c,"Inspect evidence",t.output)}
 }else{
  title(p,"Human approval and delivery","Warnings are immediate. Simulated maintenance tickets require a human decision.");
  const requests=data.events.flatMap(x=>x.requests.map(r=>({...r,event:x.id,sequence:x.sequence})));
  const g=add(p,"div",undefined,"grid");card(g,"Requests",requests.length);card(g,"Approved / stored",requests.filter(r=>r.executed).length);card(g,"Rejected",requests.filter(r=>r.decision==="reject").length);
  const r=add(p,"div",undefined,"row");
  for(const x of requests){const c=add(r,"div",undefined,"card");add(c,"div","HIGH RISK · SIMULATED TICKET","eyebrow");add(c,"h2",x.decision==="approve"?"Approved":x.decision==="reject"?"Rejected":"Pending",x.executed?"ok":"warn");add(c,"p",x.reason||x.message);list(c,[["Record",x.sequence],["Decision",x.decision||"Awaiting decision"],["Execution",x.executed?"Stored / acknowledged":"Not executed"],["Receipt",x.receipt?"Stored":"None"]]);add(c,"div",x.id.slice(0,16),"log")}
  add(p,"p","Recorded course run: "+(data.summary.live_ack_before_replay_end?"ACK before replay ended":"Live ACK not verified")+". This page only displays prior evidence; it does not send new actions.");
 }
}
$("prev").onclick=()=>{stage=Math.max(0,stage-1);render()};$("next").onclick=()=>{stage=stage===4?0:stage+1;render()};
fetch("/api/evidence").then(r=>{if(!r.ok)throw Error("Local evidence unavailable");return r.json()}).then(x=>{data=x;$("loading").classList.add("hidden");$("app").classList.remove("hidden");render()}).catch(e=>{$("loading").textContent=e.message});
</script></body></html>"""

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",type=Path,required=True)
    parser.add_argument("--full-dir",type=Path,default=Path("validation-full-v1"))
    parser.add_argument("--port",type=int,default=8505)
    args=parser.parse_args()
    evidence=load_evidence(args.run_dir,args.full_dir)
    payload=json.dumps(evidence,ensure_ascii=False,allow_nan=False).encode("utf-8")
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path=="/":
                body=HTML.encode("utf-8"); content_type="text/html; charset=utf-8"
            elif path=="/api/evidence":
                body=payload; content_type="application/json; charset=utf-8"
            elif path=="/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            else:
                self.send_error(404);return
            self.send_response(200)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers();self.wfile.write(body)
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        print(f"HealthCar recorded demo: http://127.0.0.1:{args.port}",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":
    main()
