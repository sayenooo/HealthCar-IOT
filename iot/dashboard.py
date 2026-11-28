"""HealthCar IoT — unified research monitoring dashboard."""
from contextlib import closing
import json
import os
import sqlite3
import pandas as pd
import altair as alt
import streamlit as st
from iot.core import connect
from iot.measurement_store import init
from iot.inference import init as init_inference
from iot import dashboard_data as data
from iot.dashboard_bundle import AcceptanceBundle

LABELS={"battery":"Battery","motor":"Motor","inverter":"Inverter","thermal":"Thermal","charging":"Charging"}
VIEWS=("Overview","Monitoring","AI Agent","History")
DESCRIPTIONS={"battery":"Voltage & battery state of health","motor":"Bearing classification & vibration forecast","inverter":"Vce monitoring & forecast","thermal":"Coolant temperature monitoring & forecast","charging":"Current response & session risk"}
ICONS={"battery":"🔋","motor":"⚙️","inverter":"⚡","thermal":"🌡️","charging":"🔌"}
MODE_LABELS={data.FRESH:"Measurements & new inference",data.ARCHIVED:"Archived result playback"}
STATUS={"monitoring":"Monitoring","warning":"Warning signal","review":"Review required","awaiting_data":"Awaiting data","reassessing":"Reassessing"}
ACTIONS={"continue_monitoring":"Continue monitoring","recommend_inspection":"Recommend inspection","early_warning":"Early warning","request_observations":"Request observations"}

UNITS={"SOH_percent":"% SOH","V_source_recorded":"V (source)","degC":"°C","source_acceleration_RMS":"RMS (source units)"}
PREFERRED={"bmw":"voltage_v","nasa":"capacity_ah","paderborn":"vibration_1_centered_rms","pronostia":"horizontal_centered_rms","igbt":"vce_on_median","thermal_grid":"temp","charging_grid":"current"}
CHANNEL_LABELS={"voltage_v":"Pack voltage (V)","capacity_ah":"Discharge capacity (Ah)","vibration_1_centered_rms":"Vibration RMS","horizontal_centered_rms":"Horizontal vibration RMS","vce_on_median":"On-region Vce (source units)","temp":"Temperature (source channel)","current":"Current (source channel)"}

def channel_label(channel):
    return CHANNEL_LABELS.get(channel,channel.replace("_"," "))

def default_channel(source,channels):
    return channels.index(PREFERRED[source]) if PREFERRED.get(source) in channels else 0

def fmt(value,unit=""):
    if unit=="probability" and type(value) in (float,int):
        return f"{100*value:.2f}%"
    unit=UNITS.get(unit,unit)
    if value is None:
        return "Unavailable"
    if type(value) in (float,int):
        return f"{value:.5g} {unit}".strip()
    return str(value)

def point_chart(points,columns,probability=False):
    """Show the selected sequence window, preserving gaps and nulls."""
    names={"observed":"Observed","prediction":"Model output","lower":"Lower bound","upper":"Upper bound","value":"Measurement"}
    frame=points.reset_index().melt(id_vars=["sequence"],value_vars=columns,var_name="series",value_name="plot_value").dropna(subset=["plot_value"])
    frame["series"]=frame["series"].map(names)
    if probability:
        frame["plot_value"]=frame["plot_value"]*100
    return alt.Chart(frame).mark_circle(size=35,opacity=.85).encode(
        x=alt.X("sequence:Q",title="Source record",scale=alt.Scale(zero=False),axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("plot_value:Q",title="Probability (%)" if probability else "Value (source units)",
                scale=alt.Scale(domain=[0,100]) if probability else alt.Scale(zero=False)),
        color=alt.Color("series:N",title=None,scale=alt.Scale(
            domain=list(names.values()),range=["#A8B8CD","#4CE0AD","#7C91AD","#C2A5E8","#4CE0AD"]),
            legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("sequence:Q",title="Record"),alt.Tooltip("series:N",title="Series"),alt.Tooltip("plot_value:Q",format=".5g",title="Value")]).properties(height=260)

def export(rows):
    # Only the visible, bounded task/horizon selection is exported.
    return json.dumps(rows,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")

def open_component(component):
    st.session_state["healthcar_component"]=component
    st.session_state["healthcar_view"]="Monitoring"

def render_overview(db,mode,counts=None):
    if counts is None:
        counts=data.overview(db,mode)
    st.header("System overview")
    st.caption("Historical research records across five separate component domains.")
    cols=st.columns(4)
    metrics=[
        ("Measurements" if mode==data.FRESH else "Components with results",
         f"{sum(x['measurements'] for x in counts.values()):,}" if mode==data.FRESH else str(sum(x["results"]>0 for x in counts.values()))),
        ("Model results",f"{sum(x['results'] for x in counts.values()):,}"),
        ("Model notifications",f"{sum(x['notifications'] for x in counts.values()):,}"),
        ("Open signal episodes",f"{sum(x['open_episodes'] for x in counts.values()):,}")]
    for col,(label,value) in zip(cols,metrics):
        with col,st.container(border=True):
            st.metric(label,value)
    st.subheader("Component systems")
    for components in (data.COMPONENTS[:3],data.COMPONENTS[3:]):
        for col,component in zip(st.columns(3),components):
            item=counts[component]
            with col,st.container(border=True):
                st.markdown("### "+ICONS[component]+" "+LABELS[component])
                st.caption(DESCRIPTIONS[component])
                st.metric("Model results",f"{item['results']:,}")
                if item["open_episodes"]:
                    st.markdown(f"**{item['open_episodes']:,}** open signal episodes")
                elif item["results"]:
                    st.caption("No open episodes recorded")
                else:
                    st.caption("No results yet")
                st.button("Open "+LABELS[component],key="open_"+component,on_click=open_component,args=(component,),use_container_width=True)
    st.caption("Counts are evidence coverage, not health scores. No open episode does not establish health.")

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
    channel=st.selectbox("Measurement channel",channels,index=default_channel(latest["source"],channels),format_func=channel_label,key="channel_"+latest["source"])
    st.metric(channel_label(channel),fmt(latest["measurements"][channel]))
    points=pd.DataFrame([dict(sequence=r["sequence"],value=r["measurements"][channel]) for r in rows]).set_index("sequence")
    # Points retain gaps and do not suggest an interpolated physical signal.
    if points["value"].notna().any() and pd.api.types.is_numeric_dtype(points["value"]):
        st.altair_chart(point_chart(points,["value"]),use_container_width=True)
    else:
        st.caption("No numeric values to plot for this channel in the selected window.")
    st.caption("X: replay record sequence, not a shared vehicle timeline. Missing values are omitted, never zero-filled.")
    with st.expander("Source records & provenance"):
        st.dataframe([dict(sequence=r["sequence"],source_clock=r["source_clock"],**r["measurements"]) for r in rows[-50:]],use_container_width=True,hide_index=True)
        st.json(latest["provenance"])

def render_results(rows,mode,run,stream,task,horizon,state,events,view):
    result=rows[-1]["result"]
    decision=rows[-1]["agent"]
    p=result["prediction"]
    ident=result["identity"]
    with st.container(border=True):
        st.markdown("**Agent recommendation**")
        action=decision["action"]
        title=ACTIONS.get(action,action)
        if action=="early_warning":
            st.error(title)
        elif action in ("recommend_inspection","request_observations"):
            st.warning(title)
        else:
            st.info(title)
        st.write(decision["recommendation"])
        if state:
            st.caption("Signal lifecycle: "+STATUS.get(state["state"]["status"],state["state"]["status"]))
        st.caption("Historical evidence only · informational recommendation")
    if view=="Monitoring":
        st.subheader("Monitoring & prediction")
        a,b,c=st.columns(3)
        a.metric("Observation in result",fmt(result["observation"]["value"],result["observation"]["unit"]) if result["observation"]["value"] is not None else "Not provided")
        b.metric("Model output",fmt(p["value"],p["unit"]))
        c.metric("Assessment horizon","Current" if p["horizon"]==0 else f"{p['horizon']} {p['horizon_unit'].replace('_',' ')}")
        st.caption(f"Source time: {result['timing']['as_of']} · {result['timing']['time_basis']} · {result['data_quality']}")
        if result["status"]!="available":
            st.warning("Model abstained: "+str(result["unavailable_reason"]))
        if p["kind"]=="current_classification":
            st.info("Categorical model output; no numeric forecast chart.")
        else:
            points=pd.DataFrame(data.chart_rows(rows)).set_index("sequence")
            cols=[name for name in ("observed","prediction","lower","upper") if points[name].notna().any()]
            if cols:
                st.altair_chart(point_chart(points,cols,p["unit"]=="probability"),use_container_width=True)
                st.caption("X: source record sequence. Predictions appear at their assessment/issue sequence; future targets are not observed here. Interval bounds are model-specific, not guaranteed coverage.")
            else:
                st.info("No numeric model values in the selected window.")
        if result["event_probability"] is not None:
            st.caption(result["event_probability"]["definition"])
        st.caption("Research indicators only; not physical failure probability or vehicle diagnosis.")
    elif view=="AI Agent":
        st.subheader("Agent decisions")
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
    elif view=="History":
        st.subheader("Evidence & history")
        st.caption(ident["evidence_domain"])
        st.caption(f"Asset: {ident['asset_id']} · Source: {ident['source_id']}")
        st.caption(f"Last {len(rows)} results for this task and horizon, within one source and run.")
        st.dataframe([dict(sequence=r["sequence"],source_time=r["result"]["timing"]["as_of"],status=r["result"]["status"],prediction=str(r["result"]["prediction"]["value"]),action=r["agent"]["action"]) for r in reversed(rows)],use_container_width=True,hide_index=True)
        with st.expander("Latest complete evidence"):
            st.json({"result":result,"agent":decision})
        st.download_button("Export visible result history (JSON)",export(rows),file_name="healthcar_selected_history.json",mime="application/json")

def render_selection(db_for_run,mode,component,groups,view):
    st.header(ICONS[component]+" "+LABELS[component])
    st.caption(DESCRIPTIONS[component])
    if not groups:
        st.info("No records for this component in the selected evidence mode.")
        return
    left,right=st.columns([3,2])
    with left:
        key=st.selectbox("Research asset / stream",list(groups),format_func=lambda k:f"{k[1]} · {k[0][:8]}",key="stream_"+mode+"_"+component)
    run,stream=key
    db=db_for_run(run)
    item=groups[key]
    st.caption(f"{item['measurements']:,} measurements · {item['results']:,} model results")
    tasks=data.task_options(db,mode,run,stream)
    if not tasks:
        st.info("No model results yet. Start the frozen inference worker for this measurement run.")
        render_measurements(data.measurement_rows(db,mode,run,stream))
        return
    with right:
        task,horizon=st.selectbox("Model task / horizon",tasks,format_func=lambda k:k[0].replace("_"," ").capitalize()+" · "+k[1],key="task_"+mode+"_"+run+"_"+stream)
    rows=data.result_rows(db,mode,run,stream,task,horizon)
    if not rows:
        st.info("No result records for the selected task.")
        return
    state,events=data.advisories(db,mode,run,stream,task,horizon)
    render_results(rows,mode,run,stream,task,horizon,state,events,view)
    if view=="Monitoring":
        with st.container(border=True):
            show_telemetry=st.checkbox("Show sensor telemetry & source data",value=False,key="telemetry_"+mode+"_"+run+"_"+stream)
        if show_telemetry:
            render_measurements(data.measurement_rows(db,mode,run,stream))

def navigation():
    st.sidebar.title("HealthCar")
    st.sidebar.caption("EV intelligence / Research")
    view=st.sidebar.radio("Navigation",VIEWS,key="healthcar_view")
    component=st.sidebar.radio("Component",data.COMPONENTS,format_func=LABELS.get,key="healthcar_component")
    st.sidebar.divider()
    return view,component

def main():
    st.set_page_config(page_title="HealthCar IoT",page_icon="⚡",layout="wide",initial_sidebar_state="expanded")
    st.title("HealthCar")
    st.caption("EV health monitoring · Predictive maintenance · Agentic AI")
    st.caption("RESEARCH MODE  /  Historical data from separate assets — not a live vehicle.")
    directory=os.environ.get("HEALTHCAR_IOT_ACCEPTANCE_DIR")
    view,component=navigation()
    if directory:
        st.sidebar.caption("Completed acceptance · read-only")
        st.sidebar.button("Refresh dashboard")
        try:
            with AcceptanceBundle(directory) as bundle:
                st.caption("Full acceptance: 8/8 source gates passed · revision "+bundle.report["revision"][:7])
                if view=="Overview":
                    render_overview(None,data.FRESH,bundle.overview())
                else:
                    render_selection(bundle.connection,data.FRESH,component,bundle.streams(component),view)
        except (OSError,ValueError,sqlite3.Error) as exc:
            st.error("Unable to read acceptance data: "+str(exc))
        return
    path=os.environ.get("HEALTHCAR_IOT_DB","healthcar_iot.sqlite3")
    with closing(connect(path)) as db:
        init(db)
        init_inference(db)
    mode=st.sidebar.radio("Evidence mode",[data.FRESH,data.ARCHIVED],format_func=MODE_LABELS.get,key="healthcar_mode")
    auto=st.sidebar.checkbox("Auto-refresh every 5 seconds",value=False)
    st.sidebar.button("Refresh dashboard")
    st.sidebar.caption("Read-only research controls.")
    @st.fragment(run_every="5s" if auto else None)
    def panel():
        with closing(connect(path)) as db:
            db.execute("BEGIN")
            if view=="Overview":
                render_overview(db,mode)
            else:
                render_selection(lambda run:db,mode,component,data.streams(db,mode,component),view)
    panel()

if __name__=="__main__":
    main()
