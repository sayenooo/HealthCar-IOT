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
        history=db.execute("""SELECT sequence,result_json,decision_json FROM iot_inference
            WHERE run_id=? AND stream_id=? AND task=? AND horizon=? AND sequence<=?
            ORDER BY sequence DESC LIMIT 60""",key).fetchall()
        points=[]
        for item in reversed(history):
            r=json.loads(item["result_json"])
            decision=json.loads(item["decision_json"])
            signal=("Unavailable" if r["status"]!="available" else "Warning" if r["decision"]["notification"] else "Review needed" if r["decision"]["review"] else "No model flag")
            if r["status"]!="available":
                points.append({"sequence":item["sequence"],"observed":None,"forecast":None,"signal":signal,"action":decision["action"]})
                continue
            o,p=r["observation"],r["prediction"]
            points.append({"sequence":item["sequence"],
                "observed":o["value"], "forecast":p["value"],
                "signal":signal, "action":decision["action"]})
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
<header><div class="brand">Health<span>Car.</span></div><div class="topnav"><a href="/">← Overview</a><span class="label">RECORDED RESEARCH DATA</span><a href="/workflow">IoT / approval workflow →</a></div></header>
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
const params=new URLSearchParams(location.search);let component=Object.hasOwn(names,params.get("component"))?params.get("component"):"battery", mode=params.get("mode")==="monitor"?"monitor":"predict", selection="example", serial=0;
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

GUIDED_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>HealthCar — Guided demo</title>
<style>
:root{color-scheme:dark;--bg:#0b1421;--surface:#131f30;--border:#29384b;--text:#f3f7fb;--muted:#a8b7c9;--mint:#58dbb5;--amber:#ffc27a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}header{display:flex;align-items:center;justify-content:space-between;padding:18px max(24px,5vw);border-bottom:1px solid var(--border);gap:16px}a{color:var(--muted);text-decoration:none;font-size:14px}a:hover{color:var(--mint)}.brand{font-size:26px;font-weight:800;letter-spacing:-1px;color:var(--text)}.brand span{color:var(--mint)}.links{display:flex;gap:24px;flex-wrap:wrap}main{max-width:1100px;margin:auto;padding:30px 26px}h1{font-size:clamp(30px,4vw,44px);line-height:1.12;letter-spacing:-1.6px;margin:9px 0 10px}h2{font-size:23px;margin:0 0 8px;letter-spacing:-.5px}p{margin:5px 0 13px;color:var(--muted)}.kicker{font-size:12px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;color:var(--mint)}.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:22px 0 24px}.steps button{display:flex;align-items:center;justify-content:center;gap:10px}button{font:inherit;cursor:pointer;color:var(--text);background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 17px}button[aria-current=step]{border-color:var(--mint);color:var(--mint);background:#16332f}button:focus-visible,a:focus-visible{outline:2px solid var(--mint);outline-offset:3px}button:disabled{opacity:.4;cursor:default}.stepnum{font-size:12px;font-weight:700;opacity:.75}.panel{border:1px solid var(--border);background:var(--surface);border-radius:18px;padding:26px;margin:16px 0}.label{font-size:13px;color:var(--muted);font-weight:600}.badge{display:inline-block;border:1px solid var(--border);border-radius:100px;padding:5px 12px;font-weight:700;font-size:13px;color:var(--muted)}.warn{color:var(--amber)}.mint{color:var(--mint)}.values{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:24px;margin:25px 0 18px}.value{font-size:clamp(33px,5vw,56px);letter-spacing:-1.8px;font-weight:750;line-height:1.15;overflow-wrap:anywhere}.arrow{font-size:32px;color:var(--muted)}.explain{font-size:20px;font-weight:600;margin:14px 0;line-height:1.35}.action{border-left:3px solid var(--mint);padding:2px 0 2px 18px;margin:20px 0 0}.action h2{font-size:20px}.action p{margin:4px 0;color:var(--text)}.source{color:var(--muted);font-size:12px;margin-top:15px}.actions{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-top:20px}.primary{background:var(--mint);border-color:var(--mint);color:#08251e;font-weight:750;min-width:160px}.foot{font-size:12px;color:var(--muted);margin-top:24px}.tickets{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:18px}.ticket{padding:18px;border:1px solid var(--border);border-radius:12px}.ticket h2{font-size:21px}.ticket p{font-size:14px}.trend{display:block;width:100%;height:auto;max-height:90px;margin:12px 0 0}.chartnote{font-size:12px;color:var(--muted)}details{margin-top:14px;color:var(--muted);font-size:13px}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:220px;overflow:auto}.hidden{display:none}.statusline{display:flex;align-items:center;justify-content:space-between;gap:10px}@media(max-width:640px){header{flex-wrap:wrap}main{padding:18px}.steps button{padding:10px 6px;font-size:13px;gap:4px}.values{gap:10px}.panel{padding:18px}.tickets{grid-template-columns:1fr}.links{gap:12px}.value{font-size:32px}}
</style></head><body>
<header><a href="/" class="brand">Health<span>Car</span>.</a><div class="links"><a href="/explore">Explore all 5 components</a><a href="/workflow">Technical evidence</a></div></header>
<main><div class="kicker">Health monitoring &amp; predictive maintenance</div><h1>Know what needs attention.</h1><p>Detect unusual behavior, anticipate changes, and choose a safe next step.</p>
<nav class="steps" id="steps" aria-label="Demo steps"></nav><section id="content" aria-live="polite"></section><div class="actions"><button id="back">← Back</button><span class="label" id="progress"></span><button class="primary" id="next">Next →</button></div>
<p class="foot">Recorded research examples from separate assets. No live vehicle, new inference, confirmed fault diagnosis or real maintenance dispatch.</p></main>
<script>
const $=id=>document.getElementById(id);
const add=(parent,tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;parent.append(n);return n};
const titles=["Detect","Predict","Act safely"];let index=new URLSearchParams(location.search).get("step")==="2"?2:0,version=0;
const finite=v=>typeof v==="number"&&Number.isFinite(v);
const fmt=(v,n=2)=>finite(v)?v.toFixed(n):v===null||v===undefined?"Unavailable":String(v);
const get=async url=>{const r=await fetch(url);if(!r.ok)throw Error("Recorded evidence unavailable");return r.json()};
function values(p,a,av,b,bv){const row=add(p,"div",undefined,"values");for(const [i,[label,value]] of [[a,av],[b,bv]].entries()){if(i)add(row,"div","→","arrow");const c=add(row,"div");add(c,"div",label,"label");add(c,"div",value,"value")}}
function action(p,heading,message){const x=add(p,"div",undefined,"action");add(x,"div","RECOMMENDED NEXT STEP","kicker");add(x,"h2",heading);add(x,"p",message)}
function evidence(p,data){const d=add(p,"details");add(d,"summary","View original model and agent evidence");add(d,"pre",JSON.stringify(data,null,2))}
function trend(p,points){const data=points.filter(x=>finite(x.observed));if(data.length<2)return;const lo=Math.min(...data.map(x=>x.observed)),hi=Math.max(...data.map(x=>x.observed)),first=data[0].sequence,last=data[data.length-1].sequence;const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 800 80");svg.setAttribute("class","trend");svg.setAttribute("role","img");svg.setAttribute("aria-label","Recorded battery state of health history");p.append(svg);for(const d of data){const c=document.createElementNS(svg.namespaceURI,"circle");c.setAttribute("cx",10+780*(d.sequence-first)/Math.max(1,last-first));c.setAttribute("cy",10+60*(hi-d.observed)/Math.max(.000001,hi-lo));c.setAttribute("r",2.4);c.setAttribute("fill","#58dbb5");svg.append(c)}add(p,"div","Recorded SOH history · cycles "+first+"–"+last+" · "+fmt(data[0].observed)+"% to "+fmt(data[data.length-1].observed)+"%","chartnote")}
function nextStep(d){const r=d.result,a=d.agent;const map={early_warning:"Review the warning",recommend_inspection:"Arrange an inspection review",continue_monitoring:"Continue monitoring",request_observations:"Collect more measurements"};return [map[a.action]||String(a.action).replaceAll("_"," "),a.recommendation]}
async function render(){const token=++version,p=$("content");p.replaceChildren();const nav=$("steps");nav.replaceChildren();titles.forEach((t,i)=>{const b=add(nav,"button");add(b,"span","0"+(i+1),"stepnum");add(b,"span",t);if(index===i)b.setAttribute("aria-current","step");b.onclick=()=>{index=i;render()}});$("back").disabled=index===0;$("next").textContent=index===2?"Restart demo":"Next →";$("progress").textContent=(index+1)+" / 3";
 const wait=add(p,"p","Loading recorded evidence…","panel");
 try{
 if(index===0||index===1){
 const detect=index===0,d=await get("/api/component?component=battery&mode="+(detect?"monitor&selection=warning":"predict&selection=example"));if(token!==version)return;p.replaceChildren();
 if(!d.available){add(p,"p",d.message,"panel");return}
 const r=d.result,a=d.agent,o=r.observation,f=r.prediction,signal=r.decision.notification?"Warning detected":r.decision.review?"Review required":"No model flag";
 const panel=add(p,"section",undefined,"panel"),top=add(panel,"div",undefined,"statusline");
 add(top,"div",detect?"CASE 01 · BATTERY VOLTAGE":"CASE 02 · BATTERY DEGRADATION","kicker");add(top,"span",signal,"badge "+(r.decision.notification||r.decision.review?"warn":""));
 add(panel,"h2",detect?"Is the battery behaving as expected?":"How might battery health change?");
 add(panel,"p",detect?"HealthCar compares recorded voltage with the model's expected voltage.":"HealthCar forecasts the next recorded cycle of a laboratory battery.");
 const unit=detect?" V":"%",valid=finite(o.value)&&finite(f.value);
 values(panel,detect?"Measured voltage":"Current state of health",(finite(o.value)?fmt(o.value)+unit:fmt(o.value)),detect?"Expected voltage":"Predicted state of health · "+f.horizon+" "+(f.horizon===1?"cycle":f.horizon_unit),(finite(f.value)?fmt(f.value)+unit:fmt(f.value)));
 if(valid){const diff=f.value-o.value;let explanation;if(detect){explanation=Math.abs(diff).toFixed(2)+" V "+(diff>0?"below":diff<0?"above":"from")+" the model expectation."}else{explanation="The next-cycle forecast is "+Math.abs(diff).toFixed(2)+" percentage points "+(diff<0?"lower":diff>0?"higher":"different from")+" the recorded state."}add(panel,"div",explanation,"explain "+(detect&&r.decision.notification?"warn":""))}
 if(!detect)trend(panel,d.points);
 const [heading,message]=nextStep(d);action(panel,heading,message);
 add(panel,"div",(detect?"BMW historical trip":"NASA laboratory cell")+" · "+d.stream+" · record "+d.sequence+" · "+(detect?"A model discrepancy is not a confirmed fault.":"A forecast is not a replacement date or proof of failure."),"source");
 evidence(panel,{result:r,agent:a});
 }else{
 const d=await get("/api/evidence");if(token!==version)return;p.replaceChildren();const panel=add(p,"section",undefined,"panel");
 add(panel,"div","CASE 03 · MOTOR BEARING WARNING","kicker");add(panel,"h2","The AI recommends. A human decides.");add(panel,"p","Separate Paderborn laboratory MQTT test. A warning can propose a simulated maintenance ticket, but cannot execute it without approval.");
 const requests=d.events.flatMap(e=>e.requests.map(r=>({...r,event:e.id,sequence:e.sequence})));
 const tickets=add(panel,"div",undefined,"tickets");
 for(const r of requests){const c=add(tickets,"div",undefined,"ticket");add(c,"div","RECORDED HUMAN DECISION","label");add(c,"h2",r.decision==="approve"?"Approved":r.decision==="reject"?"Rejected":"Pending",r.executed?"mint":"warn");add(c,"p",r.reason||r.message);add(c,"strong",r.executed?"Simulated action acknowledged":r.decision==="reject"?"Not executed":"No stored execution")}
 if(!requests.length)add(panel,"p","No recorded approval requests.");
 action(panel,"Keep people in control","Warnings are informational. Only a human-approved simulated ticket can be dispatched.");
 add(panel,"div","Recorded evidence · "+d.measurements+" measurements · "+d.results+" model results · "+(d.summary.live_ack_before_replay_end?"ACK recorded before replay ended.":"Live ACK not verified."),"source");
 evidence(panel,{summary:d.summary,receipts:d.counts,requests});
 }
 }catch(e){if(token===version){p.replaceChildren();add(p,"p",e.message,"panel")}}
}
$("back").onclick=()=>{index=Math.max(0,index-1);render()};$("next").onclick=()=>{index=index===2?0:index+1;render()};render();
</script></body></html>"""

HOME_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>HealthCar — Overview</title>
<style>
:root{color-scheme:dark;--bg:#0b1421;--card:#142131;--border:#2b3c50;--muted:#a8b7c9;--ink:#f4f7fb;--mint:#58dbb5;--amber:#ffbd76}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,sans-serif}header{padding:17px max(24px,5vw);border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:14px}a{color:var(--mint);text-decoration:none}.brand{font-size:27px;font-weight:800;letter-spacing:-1px;color:var(--ink)}.brand span{color:var(--mint)}.nav{display:flex;gap:20px;align-items:center;flex-wrap:wrap}.nav a{font-size:13px;color:var(--muted)}main{max-width:1180px;margin:auto;padding:27px 24px 35px}h1{font-size:clamp(30px,4vw,43px);letter-spacing:-1.5px;margin:4px 0 5px}h2{font-size:20px;margin:0 0 6px}h3{font-size:18px;margin:0}p{color:var(--muted);margin:5px 0}.label{font-size:12px;color:var(--muted);font-weight:600}.kicker{font-size:12px;color:var(--mint);font-weight:700;letter-spacing:1.2px}.hero{display:flex;align-items:center;justify-content:space-between;gap:20px;margin-bottom:23px}.primary{background:var(--mint);color:#08251e;border-radius:10px;padding:13px 19px;font-weight:750;white-space:nowrap;display:inline-block}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}.card{border:1px solid var(--border);background:var(--card);border-radius:15px;padding:17px;min-width:0}.component{display:flex;flex-direction:column;gap:9px;min-height:170px}.top{display:flex;justify-content:space-between;align-items:center;gap:8px}.mark{width:36px;height:36px;border:1px solid #365466;background:#182f3b;color:var(--mint);border-radius:10px;display:grid;place-items:center;font-weight:700;font-size:19px}.title{display:flex;align-items:center;gap:10px}.number{font-size:25px;font-weight:750;letter-spacing:-.6px}.signal{color:var(--amber)}.bottom{display:flex;justify-content:space-between;gap:8px;align-items:center;margin-top:auto;border-top:1px solid var(--border);padding-top:9px}.bottom a{font-weight:650;font-size:13px}.banner{border:1px solid #325d57;background:#112a2a;border-radius:15px;padding:17px 20px;display:flex;justify-content:space-between;gap:15px;align-items:center}.stats{display:flex;gap:25px;flex-wrap:wrap;margin:15px 0}.stats div{border-left:2px solid var(--border);padding-left:12px}.stats strong{display:block;font-size:22px}.foot{font-size:12px;margin-top:15px;color:var(--muted)}a:focus-visible{outline:2px solid var(--mint);outline-offset:3px}@media(max-width:800px){.grid{grid-template-columns:repeat(2,1fr)}.hero,.banner{align-items:start;flex-direction:column}}@media(max-width:480px){.grid{grid-template-columns:1fr}header{flex-wrap:wrap}}
</style></head><body><header><a class="brand" href="/">Health<span>Car.</span></a><nav class="nav"><a href="/guided">60-second demo</a><a href="/workflow">Technical evidence</a><span class="label">RESEARCH MODE</span></nav></header>
<main><div class="hero"><div><div class="kicker">EV HEALTH INTELLIGENCE</div><h1>Know what needs attention.</h1><p>Monitor current behavior, anticipate changes and review maintenance advice.</p></div><a class="primary" href="/guided">Start guided demo →</a></div>
<div class="top"><h2>Component overview</h2><span class="label">Recorded research signals</span></div>
<p class="label">Five separate research domains, not one synchronized vehicle. Counts below refer to recorded model notifications, not confirmed faults or current health.</p>
<section class="grid" id="components" aria-live="polite"></section>
<div class="banner"><div><div class="kicker">AI MAINTENANCE ASSISTANT</div><h2>From a warning to a safe decision.</h2><p>Review a recorded motor warning and see how human approval controls simulated actions.</p></div><a href="/guided?step=2" class="primary">See decision →</a></div>
<section id="stats" class="stats"></section><div class="foot">Historical software validation. No live vehicle data, autonomous repairs or verified physical-failure diagnosis.</div></main>
<script>
const el=(p,t,v,c)=>{const n=document.createElement(t);if(v!==undefined)n.textContent=String(v);if(c)n.className=c;p.append(n);return n};
const data=[["battery","Battery","▣","Pack voltage","Next-cycle battery health"],["motor","Motor","⚙","Bearing condition","Future vibration"],["inverter","Inverter","ϟ","On-state voltage","Future on-state voltage"],["thermal","Thermal","°","Coolant temperature","Temperature in 120 seconds"],["charging","Charging","↯","Charging current","Session termination-code risk"]];
const fmt=n=>typeof n==="number"?n.toLocaleString("en-US"):"Unavailable";
function render(d){const p=document.getElementById("components");p.replaceChildren();for(const [id,name,icon,monitor,predict] of data){const c=el(p,"article",undefined,"card component"),top=el(c,"div",undefined,"top"),t=el(top,"div",undefined,"title");el(t,"span",icon,"mark");el(t,"h3",name);const m=d.components?.[id];el(c,"div",m?fmt(m.notifications)+" recorded notifications":"Evidence unavailable","number "+(m&&m.notifications>0?"signal":""));el(c,"div","Monitor: "+monitor,"label");el(c,"div","Predict: "+predict,"label");const b=el(c,"div",undefined,"bottom");el(b,"span",m?fmt(m.results)+" model results":"Historical research","label");const a=el(b,"a","View component →");a.href="/explore?component="+id+"&mode=monitor"}const s=document.getElementById("stats");s.replaceChildren();for(const [label,value] of [["Measurements",d.totals?.received],["Model results",d.totals?.results],["Source gates passed",d.gates]]){const x=el(s,"div");el(x,"strong",fmt(value)+(label==="Source gates passed"&&typeof value==="number"?"/8":""));el(x,"span",label,"label")}}
fetch("/api/overview").then(async r=>{if(!r.ok)throw Error("Unable to load acceptance report");return r.json()}).then(render).catch(e=>{render({});el(document.getElementById("stats"),"p",e.message)});
</script></body></html>"""

def overview_report(full_dir):
    report = read_json(full_dir/"acceptance.json")
    if report.get("status") != "passed" or report.get("validation_mode") != "full":
        raise ValueError("Completed full acceptance required.")
    gates=report["gates"]
    expected={spec[0] for modes in CASES.values() for spec in modes.values()}
    if set(gates)!=expected:
        raise ValueError("Unexpected source collection.")
    parts={}
    for c,modes in CASES.items():
        keys={spec[0] for spec in modes.values()}
        parts[c]={k:sum(gates[src][k] for src in keys) for k in ("received","results","notifications")}
    return {"components":parts,"totals":{k:sum(g[k] for g in gates.values()) for k in ("received","results","notifications")},"gates":len(gates)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--full-dir",type=Path,default=Path("validation-full-v1"))
    p.add_argument("--port",type=int,default=8505)
    args=p.parse_args()
    course=load_evidence(args.run_dir,args.full_dir)
    app_html=Path(__file__).with_name("health_app.html").read_bytes()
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
            if url.path=="/":
                self.reply(200,app_html,"text/html; charset=utf-8")
            elif url.path in ("/overview","/guided","/explore","/workflow"):
                self.reply(200,(HOME_HTML if url.path=="/overview" else GUIDED_HTML if url.path=="/guided" else HTML if url.path=="/explore" else WORKFLOW_HTML.replace("<main>","<main><p><a href=\"/guided\" style=\"color:#53e0bb\">← Back to guided demo</a></p>",1)).encode(),"text/html; charset=utf-8")
            elif url.path=="/api/overview":
                try:
                    self.json_reply(200,overview_report(args.full_dir))
                except (OSError,ValueError,KeyError,TypeError) as e:
                    self.json_reply(500,{"error":str(e)})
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
