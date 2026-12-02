"""HealthCar monitoring-first website: recorded evidence, no writes or new inference."""
import argparse
from contextlib import closing
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from iot.demo_web import read_db, read_json, load_evidence, HTML as WORKFLOW_HTML

# Each mode points to an independent research asset, not a synchronized vehicle.
CASES = {
    "battery": {
        "monitor": ("bmw", 0, "Pack voltage", "BMW road-trip measurements"),
        "predict": ("nasa", 1, "Battery state of health", "NASA laboratory cell capacity"),
    },
    "motor": {
        "monitor": ("paderborn", 0, "Bearing condition", "Paderborn laboratory bearings"),
        "predict": ("pronostia", 300, "Future vibration indicator", "PRONOSTIA laboratory bearings"),
    },
    "inverter": {
        "monitor": ("igbt", 0, "On-state voltage (Vce)", "NASA laboratory IGBT devices"),
        "predict": ("igbt", 60, "Future on-state voltage", "NASA laboratory IGBT devices"),
    },
    "thermal": {
        "monitor": ("thermal_grid", 0, "Coolant inlet temperature", "TUM CUPRA Born historical trips"),
        "predict": ("thermal_grid", 120, "Coolant temperature forecast", "TUM CUPRA Born historical trips"),
    },
    "charging": {
        "monitor": ("charging_grid", 0, "Charging current response", "Controlled charging recordings"),
        "predict": ("session_risk", 30, "Technical termination-code risk", "Historical charging sessions"),
    },
}
# Session risk horizon is stored in minutes; all labels come from the result.
PREFERRED_STREAM = {"nasa":"nasa_B0018", "igbt":"igbt_Device5__1"}

def get_case(full_dir, component, mode, selection="example"):
    source, horizon, label, description = CASES[component][mode]
    report=read_json(full_dir/"acceptance.json")
    if report.get("status")!="passed" or report.get("validation_mode")!="full":
        raise ValueError("A completed full acceptance collection is required.")
    gate=report["gates"][source]
    run=gate["run_id"]
    with closing(read_db(full_dir/source/"iot.sqlite3")) as db:
        # Select one actual recorded result. Warning preference is only for
        # monitoring or an explicitly selected warning example.
        common="run_id=? AND json_extract(result_json,'$.status')='available'"
        args=[run]
        positive="CAST(horizon AS REAL)>0"
        if mode=="monitor":
            common+=" AND CAST(horizon AS REAL)=0"
        else:
            common+=" AND "+positive
        preference = []
        params=[]
        if selection=="warning" or (selection=="example" and mode=="monitor"):
            preference.append("CASE WHEN json_extract(result_json,'$.decision.notification')=1 THEN 0 WHEN json_extract(result_json,'$.decision.review')=1 THEN 1 ELSE 2 END")
        if mode=="predict":
            preference.append("CASE WHEN CAST(horizon AS REAL)=? THEN 0 ELSE 1 END")
            params.append(horizon)
        if source in PREFERRED_STREAM:
            preference.append("CASE WHEN stream_id=? THEN 0 ELSE 1 END")
            params.append(PREFERRED_STREAM[source])
        preference.append("rowid DESC")
        row=db.execute("SELECT * FROM iot_inference WHERE "+common+" ORDER BY "+",".join(preference)+" LIMIT 1",args+params).fetchone()
        if not row:
            return {"available":False,"label":label,"description":description,
                    "message":"No available recorded result for this assessment mode."}
        result=json.loads(row["result_json"])
        agent=json.loads(row["decision_json"])
        key=(run,row["stream_id"],row["task"],row["horizon"],row["sequence"])
        history=db.execute("""SELECT sequence,result_json FROM iot_inference
            WHERE run_id=? AND stream_id=? AND task=? AND horizon=? AND sequence<=?
            ORDER BY sequence DESC LIMIT 60""",key).fetchall()
        points=[]
        for item in reversed(history):
            r=json.loads(item["result_json"])
            if r["status"]!="available":
                points.append({"sequence":item["sequence"],"observed":None,"forecast":None})
                continue
            o,p=r["observation"],r["prediction"]
            points.append({"sequence":item["sequence"],
                "observed":o["value"] if type(o["value"]) in (int,float) else None,
                "forecast":p["value"] if type(p["value"]) in (int,float) else None})
        m=db.execute("SELECT payload FROM iot_measurements WHERE run_id=? AND stream_id=? AND sequence=?",
                     (run,row["stream_id"],row["sequence"])).fetchone()
        sensor=json.loads(m["payload"]) if m else {}
        return {"available":True,"component":component,"mode":mode,"source":source,"label":label,
            "description":description,"run":run,"stream":row["stream_id"],"sequence":row["sequence"],
            "result":result,"agent":agent,"points":points,"sensor":sensor.get("measurements",{}),
            "source_clock":sensor.get("source_clock"),"source_results":gate["results"]}

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>HealthCar — Component intelligence</title>
<style>
:root{color-scheme:dark;--bg:#0c1420;--panel:#142031;--line:#2a3b4e;--ink:#f0f5fb;--muted:#9eafc2;--accent:#58dbb5;--warning:#ffbe76}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,sans-serif}header{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:16px 4vw;border-bottom:1px solid var(--line)}.brand{font-size:25px;font-weight:800;letter-spacing:-1px}.brand span,.accent{color:var(--accent)}.label{font-size:12px;color:var(--muted);font-weight:600;letter-spacing:.5px}.topnav{display:flex;gap:10px;align-items:center}a{color:var(--accent);text-decoration:none}main{max-width:1240px;margin:auto;padding:24px 26px 38px}h1{font-size:35px;letter-spacing:-1.4px;margin:0 0 5px}h2{font-size:22px;letter-spacing:-.5px;margin:0 0 9px}h3{font-size:15px;margin:0 0 8px}p{margin:5px 0 12px;color:var(--muted)}.tabs,.modes{display:flex;gap:8px;overflow:auto;margin:17px 0}button{background:#182639;color:var(--ink);border:1px solid var(--line);font:inherit;border-radius:10px;padding:11px 15px;cursor:pointer;white-space:nowrap}button:hover{border-color:var(--accent)}button.active{background:var(--accent);color:#09241e;font-weight:700;border-color:var(--accent)}.tabs button{flex:1}.modes button{min-width:140px}.card{background:var(--panel);border:1px solid var(--line);border-radius:15px;padding:17px;min-width:0}.summary{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.value{font-size:clamp(23px,3vw,36px);font-weight:750;letter-spacing:-.8px;overflow-wrap:anywhere}.unit{font-size:13px;color:var(--muted)}.grid{display:grid;grid-template-columns:1.4fr 1fr;gap:12px;margin-top:12px}.status{font-weight:700;font-size:23px}.warn{color:var(--warning)}.muted{color:var(--muted)}.line{display:flex;justify-content:space-between;gap:10px;border-top:1px solid var(--line);padding:9px 0;overflow-wrap:anywhere}.recommendation{font-size:20px;line-height:1.4;margin:10px 0;color:var(--ink)}.chart{width:100%;height:auto;display:block}.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--muted)}.legend i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}.foot{font-size:12px;color:var(--muted);margin-top:18px}details{margin-top:12px;border-top:1px solid var(--line);padding-top:9px}summary{cursor:pointer;color:var(--accent)}pre{max-height:220px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}.hidden{display:none}#context{font-size:13px;color:var(--muted);margin-bottom:14px}#load{padding:24px}.hero{display:flex;justify-content:space-between;align-items:end;gap:15px}button:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:3px}@media(max-width:760px){.summary,.grid{grid-template-columns:1fr}.hero{align-items:start;flex-direction:column}.tabs button{flex:none}main{padding:18px}header{flex-wrap:wrap}}
</style></head><body>
<header><div class="brand">Health<span>Car.</span></div><div class="topnav"><span class="label">RECORDED RESEARCH DATA</span><a href="/workflow">IoT / approval workflow →</a></div></header>
<main><div class="hero"><div><div class="label accent">COMPONENT INTELLIGENCE</div><h1>Monitor. Predict. Act.</h1><p>Understand the current evidence, the next prediction and the recommended response.</p></div></div>
<nav id="components" class="tabs" aria-label="Components"></nav><nav id="modes" class="modes" aria-label="Assessment mode"></nav><nav id="cases" class="modes" aria-label="Recorded example"></nav>
<div id="load" class="card">Loading recorded evidence…</div><div id="view" class="hidden"></div>
<div class="foot">Historical measurements from separate research assets, not a live vehicle. Model flags are not confirmed faults. Recommendations are advisory; no vehicle control or new inference.</div></main>
<script>
const $=id=>document.getElementById(id), el=(tag,t,c)=>{const n=document.createElement(tag);if(t!==undefined)n.textContent=String(t);if(c)n.className=c;return n}, add=(p,tag,t,c)=>{const n=el(tag,t,c);p.append(n);return n};
const names={battery:"Battery",motor:"Motor",inverter:"Inverter",thermal:"Thermal",charging:"Charging"};
const units={SOH_percent:"% SOH",degC:"°C",V_source_recorded:"V (source)",probability:"%",source_acceleration_RMS:"RMS (source units)"};
const fmt=(v,u)=>v===null||v===undefined?"Not available":typeof v==="number"?(u==="probability"?(v*100).toFixed(2)+"%":v.toLocaleString("en-US",{maximumFractionDigits:4})+(u?" "+(units[u]||u):"")):String(v);
const raw=v=>v===null||v===undefined?"Not available":typeof v==="object"?JSON.stringify(v):String(v);
const pretty=s=>String(s||"").replaceAll("_"," ");
const metric=(p,t,v,sub)=>{const c=add(p,"section",undefined,"card");add(c,"div",t,"label");add(c,"div",v,"value");if(sub)add(c,"div",sub,"unit");return c};
const details=(p,t,data)=>{const d=add(p,"details");add(d,"summary",t);add(d,"pre",JSON.stringify(data,null,2))};
const line=(p,k,v)=>{const r=add(p,"div",undefined,"line");add(r,"span",k,"muted");add(r,"strong",raw(v))};
let component="battery", mode="predict", selection="example", serial=0;
const svgNS="http://www.w3.org/2000/svg";
function plot(p,points,oUnit,pUnit){
 const same=oUnit===pUnit, prob=pUnit==="probability", factor=prob?100:1;
 const series=[{key:"forecast",color:"#58dbb5",name:mode==="predict"?"Forecast at issue record":"Model output"}];
 if(same)series.unshift({key:"observed",color:"#a4b8d0",name:"Recorded observation"});
 const values=points.flatMap(x=>series.map(s=>x[s.key]).filter(v=>typeof v==="number"&&Number.isFinite(v)).map(v=>v*factor));
 if(!values.length){add(p,"p","This assessment is categorical or has no numeric history. See the model output above.");return}
 let lo=Math.min(...values),hi=Math.max(...values);if(lo===hi){lo-=Math.max(Math.abs(lo)*.01,.001);hi+=Math.max(Math.abs(hi)*.01,.001)}
 const svg=document.createElementNS(svgNS,"svg");svg.setAttribute("viewBox","0 0 600 230");svg.setAttribute("class","chart");svg.setAttribute("role","img");svg.setAttribute("aria-label","Recorded observations and model outputs by issue record");p.append(svg);
 function shape(tag,attrs,t){const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(t!==undefined)n.textContent=t;svg.append(n);return n}
 for(let i=0;i<4;i++){const y=20+i*55;shape("line",{x1:65,y1:y,x2:580,y2:y,stroke:"#2a3b4e"});shape("text",{x:57,y:y+4,fill:"#9eafc2","text-anchor":"end","font-size":11},(hi-(hi-lo)*i/3).toPrecision(4))}
 const xlo=points[0].sequence,xhi=points[points.length-1].sequence;
 const px=x=>65+515*(x-xlo)/Math.max(1,xhi-xlo), py=y=>20+165*(hi-y)/(hi-lo);
 for(const s of series){let prev=null;for(const pt of points){const v=pt[s.key];if(typeof v!=="number"||!Number.isFinite(v)){prev=null;continue}const x=px(pt.sequence),y=py(v*factor);if(prev)shape("line",{x1:prev.x,y1:prev.y,x2:x,y2:y,stroke:s.color,"stroke-width":1.5});shape("circle",{cx:x,cy:y,r:2.3,fill:s.color});prev={x,y}}}
 shape("text",{x:65,y:209,fill:"#9eafc2","font-size":11},String(xlo));shape("text",{x:580,y:209,fill:"#9eafc2","font-size":11,"text-anchor":"end"},String(xhi));
 const legend=add(p,"div",undefined,"legend");for(const s of series){const l=add(legend,"span");const i=add(l,"i");i.style.background=s.color;l.append(document.createTextNode(s.name))}
 add(p,"p","Record sequence, not elapsed vehicle time. "+(mode==="predict"?"Forecasts are shown at their issue record, not as observed future outcomes. ":"")+(same?"":"Observation and model units differ; only model output is plotted."));
}
function nav(){for(const [id,items,current,callback] of [["components",Object.entries(names),component,x=>component=x],["modes",[["monitor","Monitoring · now"],["predict","Prediction · next"]],mode,x=>mode=x],["cases",[["example","Representative record"],["warning","Show warning / review example"]],selection,x=>selection=x]]){const n=$(id);n.replaceChildren();for(const [k,t] of items){const b=add(n,"button",t,k===current?"active":"");b.setAttribute("aria-pressed",String(k===current));b.onclick=()=>{callback(k);load()}}}}
function render(d){
 const p=$("view");p.replaceChildren();add(p,"h2",names[component]+" — "+d.label);add(p,"div",d.description+(d.available?" · "+d.stream+" · record "+d.sequence:""),"label");
 if(!d.available){add(p,"p",d.message);return}
 const r=d.result,a=d.agent,o=r.observation,f=r.prediction, flagged=r.decision.notification, review=r.decision.review;
 const s=add(p,"div",undefined,"summary");metric(s,"01 · OBSERVED",fmt(o.value,o.unit),"Recorded input / observation");
 const horizon=mode==="predict"?raw(f.horizon)+" "+pretty(f.horizon_unit):"Current assessment";
 metric(s,mode==="predict"?"02 · PREDICTED":"02 · MODEL ASSESSMENT",fmt(f.value,f.unit),horizon);
 if(mode==="predict"&&o.unit===f.unit&&typeof o.value==="number"&&typeof f.value==="number"&&f.unit!=="probability"&&f.kind!=="current_classification"){const diff=f.value-o.value;add(s.children[1],"div","Change from observation: "+(diff>0?"+":"")+fmt(diff,f.unit),"unit")}const status=flagged?"Warning":review?"Review required":"No flag";
 const c=metric(s,"03 · MODEL SIGNAL",status,"Not a confirmed fault");if(flagged||review)c.querySelector(".value").classList.add("warn");
 const g=add(p,"div",undefined,"grid"),left=add(g,"section",undefined,"card"),right=add(g,"section",undefined,"card");
 add(left,"h3",mode==="predict"?"Recorded history & model forecast":"Recorded monitoring history");plot(left,d.points,o.unit,f.unit);
 if(r.event_probability?.definition)add(left,"p",r.event_probability.definition);
 add(right,"div","WHAT SHOULD WE DO?","label accent");const actionText={early_warning:"Review the warning",recommend_inspection:"Inspect the component",continue_monitoring:"Continue monitoring",request_observations:"Collect more valid measurements"};add(right,"div",actionText[a.action]||pretty(a.action),"status "+(flagged||review?"warn":"accent"));const reasons={early_warning:"The recorded model raised a notification. Review the evidence before authorizing any maintenance.",recommend_inspection:"The model flagged this record for review. An inspection is advised, not an automatic repair.",continue_monitoring:"No current review flag was recorded. This does not prove the component is healthy.",request_observations:"The evidence is insufficient. Collect valid observations before reassessing."};add(right,"div",reasons[a.action]||a.recommendation,"recommendation");add(right,"div","ORIGINAL POLICY RECOMMENDATION","label");add(right,"p",a.recommendation);
 line(right,"Decision reason",pretty(a.reason));line(right,"Recent evidence",a.context?.window_records);line(right,"Source time",r.timing.as_of);
 add(right,"p","This is the actual stored recommendation from the contextual policy, not an invented repair instruction.");
 details(left,"Sensor measurements",d.sensor);details(right,"Model and agent evidence",{result:r,agent:a});
 if(selection==="warning"&&!flagged&&!review)add(p,"p","No warning or review flag was found for the available records in this mode.");add(p,"div","Recorded evidence · "+fmt(d.source_results)+" results in this source · run "+d.run.slice(0,12),"foot");
}
async function load(){nav();const token=++serial;$("view").classList.add("hidden");$("load").classList.remove("hidden");$("load").textContent="Loading recorded "+names[component]+" evidence…";
 try{const r=await fetch("/api/component?component="+encodeURIComponent(component)+"&mode="+mode+"&selection="+selection);const d=await r.json();if(token!==serial)return;if(!r.ok)throw Error(d.error||"Unable to read evidence");render(d);$("view").classList.remove("hidden");$("load").classList.add("hidden")}catch(e){if(token===serial)$("load").textContent=e.message}}
load();
</script></body></html>"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--full-dir",type=Path,default=Path("validation-full-v1"))
    p.add_argument("--port",type=int,default=8505)
    args=p.parse_args()
    course=load_evidence(args.run_dir,args.full_dir)
    @lru_cache(maxsize=20)
    def component(c,m,s):
        return get_case(args.full_dir,c,m,s)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,body,kind):
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers()
            self.wfile.write(body)
        def json_reply(self,status,obj):
            self.reply(status,json.dumps(obj,ensure_ascii=False,allow_nan=False).encode(),"application/json; charset=utf-8")
        def do_GET(self):
            url=urlsplit(self.path)
            if url.path in ("/","/workflow"):
                self.reply(200,(HTML if url.path=="/" else WORKFLOW_HTML.replace("<main>","<main><p><a href=\"/\" style=\"color:#53e0bb\">← Back to monitoring and prediction</a></p>",1)).encode(),"text/html; charset=utf-8")
            elif url.path=="/api/evidence":
                self.json_reply(200,course)
            elif url.path=="/api/component":
                q=parse_qs(url.query)
                c=q.get("component",[""])[0]
                m=q.get("mode",[""])[0]
                s=q.get("selection",["example"])[0]
                if c not in CASES or m not in CASES[c] or s not in ("example","warning"):
                    self.json_reply(400,{"error":"Unknown component or mode"});return
                try:
                    self.json_reply(200,component(c,m,s))
                except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:
                    self.json_reply(500,{"error":"Cannot load recorded component evidence: "+str(e)})
                except Exception as e:
                    self.json_reply(500,{"error":"Unable to read the selected data: "+str(e)})
            elif url.path=="/favicon.ico":
                self.send_response(204);self.end_headers()
            else:
                self.send_error(404)
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        print(f"HealthCar monitoring & prediction: http://127.0.0.1:{args.port}/",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":
    main()
