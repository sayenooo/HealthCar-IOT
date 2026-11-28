"""HealthCar IoT — unified research monitoring dashboard."""
from contextlib import closing
import json
import os
import sqlite3
import pandas as pd
import streamlit as st
from iot.core import connect
from iot.measurement_store import init
from iot.inference import init as init_inference
from iot import dashboard_data as data
from iot.dashboard_bundle import AcceptanceBundle

LABELS={"battery":"Battery","motor":"Motor","inverter":"Inverter","thermal":"Thermal","charging":"Charging"}
MODE_LABELS={data.FRESH:"Measurements & new inference",data.ARCHIVED:"Archived result playback"}
STATUS={"monitoring":"Monitoring","warning":"Warning signal","review":"Review required","awaiting_data":"Awaiting data","reassessing":"Reassessing"}
ACTIONS={"continue_monitoring":"Continue monitoring","recommend_inspection":"Recommend inspection","early_warning":"Early warning","request_observations":"Request observations"}

def fmt(value,unit=""):
    if value is None:
        return "Unavailable"
    if type(value) in (float,int):
        return f"{value:.5g} {unit}".strip()
    return str(value)

def export(rows):
    # Only the visible, bounded task/horizon selection is exported.
    return json.dumps(rows,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")

def render_overview(db,mode,counts=None):
    if counts is None:
        counts=data.overview(db,mode)
    st.caption("Selected evidence collection • separate assets, not a single vehicle")
    columns=st.columns(4)
    columns[0].metric("Measurements" if mode==data.FRESH else "Components with results",
                      f"{sum(x['measurements'] for x in counts.values()):,}" if mode==data.FRESH else str(sum(x["results"]>0 for x in counts.values())))
    columns[1].metric("Model results",f"{sum(x['results'] for x in counts.values()):,}")
    columns[2].metric("Model notifications",f"{sum(x['notifications'] for x in counts.values()):,}")
    columns[3].metric("Open signal episodes",f"{sum(x['open_episodes'] for x in counts.values()):,}")
    for col,component in zip(st.columns(5),data.COMPONENTS):
        item=counts[component]
        with col:
            st.markdown("**"+LABELS[component]+"**")
            st.metric("Results",f"{item['results']:,}",label_visibility="visible")
            st.caption(f"{item['measurements']:,} measurements" if mode==data.FRESH else "Archived evidence")
            if item["open_episodes"]:
                st.caption(f"{item['open_episodes']} open signal episodes")
            elif item["results"]:
                st.caption("No open episodes recorded")
            else:
                st.caption("No model results yet")
    st.caption("Counts are research records, not a health score. Legacy runs may lack advisory lifecycle records.")

def render_measurements(rows):
    st.subheader("Telemetry")
    if not rows:
        st.info("No measurements for this selection. Archived results do not include a raw telemetry stream.")
        return
    latest=rows[-1]
    st.caption(f"{latest['representation']} • {latest['clock_basis']} • last {len(rows)} records")
    if latest["source"]=="session_risk":
        st.caption("Reported session starts and outcome reports · source-local time · no physical sensor signal")
        st.dataframe([dict(sequence=r["sequence"],source_clock=r["source_clock"],kind=r["context"]["kind"],row_id=r["context"]["row_id"]) for r in rows[-50:]],use_container_width=True,hide_index=True)
        with st.expander("Latest event provenance"):
            st.json({"context":latest["context"],"provenance":latest["provenance"]})
        return
    channels=list(latest["measurements"])
    channel=st.selectbox("Measurement channel",channels,key="channel_"+latest["source"])
    st.metric(channel,fmt(latest["measurements"][channel]))
    points=pd.DataFrame([dict(sequence=r["sequence"],value=r["measurements"][channel]) for r in rows]).set_index("sequence")
    # Points retain gaps and do not suggest an interpolated physical signal.
    st.scatter_chart(points,y="value")
    st.caption("X: replay record sequence, not a shared vehicle timeline. Missing values are omitted, never zero-filled.")
    with st.expander("Source records & provenance"):
        st.dataframe([dict(sequence=r["sequence"],source_clock=r["source_clock"],**r["measurements"]) for r in rows[-50:]],use_container_width=True,hide_index=True)
        st.json(latest["provenance"])

def render_results(rows,mode,run,stream,task,horizon,state,events):
    result=rows[-1]["result"]
    decision=rows[-1]["agent"]
    p=result["prediction"]
    ident=result["identity"]
    st.caption(ident["evidence_domain"])
    st.caption(f"Asset: {ident['asset_id']} · Source: {ident['source_id']}")
    prediction_tab,agent_tab,history_tab=st.tabs(["Monitoring & prediction","Agent decisions","Evidence & history"])
    with prediction_tab:
        a,b,c=st.columns(3)
        a.metric("Latest observation",fmt(result["observation"]["value"],result["observation"]["unit"]))
        b.metric("Model output",fmt(p["value"],p["unit"]))
        c.metric("Forecast horizon",f"{p['horizon']} {p['horizon_unit']}")
        st.caption(f"Source time: {result['timing']['as_of']} · {result['timing']['time_basis']} · {result['data_quality']}")
        if result["status"]!="available":
            st.warning("Model abstained: "+str(result["unavailable_reason"]))
        if p["kind"]=="current_classification":
            st.info("Categorical model output; no numeric forecast chart.")
        else:
            points=pd.DataFrame(data.chart_rows(rows)).set_index("sequence")
            cols=[name for name in ("observed","prediction","lower","upper") if points[name].notna().any()]
            if cols:
                st.scatter_chart(points,y=cols)
                st.caption("X: source record sequence. Predictions appear at their assessment/issue sequence; future targets are not observed here. Interval bounds are model-specific, not guaranteed coverage.")
            else:
                st.info("No numeric model values in the selected window.")
        if result["event_probability"] is not None:
            st.caption(result["event_probability"]["definition"])
        st.caption("Research indicators only; not physical failure probability or vehicle diagnosis.")
    with agent_tab:
        st.subheader(ACTIONS.get(decision["action"],decision["action"]))
        st.write(decision["recommendation"])
        st.caption("Policy: "+decision.get("policy_version","legacy agent v1")+" · informational only")
        context=decision.get("context")
        if context:
            a,b,c=st.columns(3)
            a.metric("Recent records",context["window_records"])
            b.metric("Consecutive review flags",context["consecutive_reviews"])
            c.metric("Unavailable records",context["unavailable"])
        if state:
            s=state["state"]
            st.markdown("**Signal lifecycle:** "+STATUS.get(s["status"],s["status"]))
            st.caption(f"Last lifecycle sequence: {state['sequence']} · Episode start: {s['episode_start']} · Peak: {s['peak']}")
        else:
            st.info("Lifecycle history not recorded for this selection.")
        if events:
            st.dataframe([dict(sequence=e["sequence"],source_time=e["source_clock"],transition=e["transition"],status=e["status"],recommendation=e["detail"]["recommendation"]) for e in events],use_container_width=True,hide_index=True)
        st.caption("Missing data never proves health. A subsided signal does not establish repair.")
    with history_tab:
        st.caption(f"Last {len(rows)} results for this task and horizon, within one source and run.")
        st.dataframe([dict(sequence=r["sequence"],source_time=r["result"]["timing"]["as_of"],status=r["result"]["status"],prediction=str(r["result"]["prediction"]["value"]),action=r["agent"]["action"]) for r in reversed(rows)],use_container_width=True,hide_index=True)
        with st.expander("Latest complete evidence"):
            st.json({"result":result,"agent":decision})
        st.download_button("Export visible result history (JSON)",export(rows),file_name="healthcar_selected_history.json",mime="application/json")

def render_selection(db_for_run,mode,component,groups):
    st.divider()
    st.header(LABELS[component])
    if not groups:
        st.info("No records for this component in the selected evidence mode.")
        return
    key=st.selectbox("Source stream / run",list(groups),format_func=lambda k:f"{k[1]} · run {k[0][:8]}",key="stream_"+mode+"_"+component)
    run,stream=key
    db=db_for_run(run)
    item=groups[key]
    st.caption(f"{item['measurements']:,} measurements · {item['results']:,} model results")
    render_measurements(data.measurement_rows(db,mode,run,stream))
    tasks=data.task_options(db,mode,run,stream)
    if not tasks:
        st.info("No model results yet. Start the frozen inference worker for this measurement run.")
        return
    task,horizon=st.selectbox("Model task / horizon",tasks,format_func=lambda k:k[0].replace("_"," ")+" · horizon "+k[1],key="task_"+mode+"_"+run+"_"+stream)
    rows=data.result_rows(db,mode,run,stream,task,horizon)
    if not rows:
        st.info("No result records for the selected task.")
        return
    state,events=data.advisories(db,mode,run,stream,task,horizon)
    render_results(rows,mode,run,stream,task,horizon,state,events)

def main():
    st.set_page_config(page_title="HealthCar IoT",page_icon="⚡",layout="wide")
    st.title("HealthCar")
    st.caption("EV health monitoring · Research telemetry · Agentic AI")
    st.info("Historical source replay, not a live connected vehicle. The five components use separate research assets.")
    directory=os.environ.get("HEALTHCAR_IOT_ACCEPTANCE_DIR")
    if directory:
        st.sidebar.caption("Completed acceptance · read-only")
        component=st.sidebar.radio("Component",data.COMPONENTS,format_func=LABELS.get)
        st.sidebar.button("Refresh dashboard")
        try:
            with AcceptanceBundle(directory) as bundle:
                st.caption("Full acceptance report: 8/8 source gates passed · revision "+bundle.report["revision"][:7])
                render_overview(None,data.FRESH,bundle.overview())
                render_selection(bundle.connection,data.FRESH,component,bundle.streams(component))
        except (OSError,ValueError,sqlite3.Error) as exc:
            st.error("Unable to open verified acceptance bundle: "+str(exc))
        return
    path=os.environ.get("HEALTHCAR_IOT_DB","healthcar_iot.sqlite3")
    with closing(connect(path)) as db:
        init(db)
        init_inference(db)
    mode=st.sidebar.radio("Evidence mode",[data.FRESH,data.ARCHIVED],format_func=MODE_LABELS.get)
    component=st.sidebar.radio("Component",data.COMPONENTS,format_func=LABELS.get)
    auto=st.sidebar.checkbox("Auto-refresh every 5 seconds",value=False)
    st.sidebar.button("Refresh dashboard")
    st.sidebar.caption("All controls are read-only with respect to research outputs.")
    @st.fragment(run_every="5s" if auto else None)
    def panel():
        with closing(connect(path)) as db:
            db.execute("BEGIN")
            render_overview(db,mode)
            render_selection(lambda run:db,mode,component,data.streams(db,mode,component))
    panel()

if __name__=="__main__":
    main()
