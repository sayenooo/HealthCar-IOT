"""Single dashboard for saved-result IoT research playback."""
from contextlib import closing
import os
import json
import streamlit as st
from iot.core import connect
from iot.measurement_store import init
from iot.inference import init as init_inference

st.set_page_config(page_title="HealthCar IoT", page_icon="⚡", layout="wide")
st.title("HealthCar · IoT")
st.caption("Research replay • Separate source assets • Advisory decisions only")
st.warning("Historical research measurements and separate model-result modes; not live vehicle data or a validated whole-vehicle diagnosis.")
db_path = os.environ.get("HEALTHCAR_IOT_DB","healthcar_iot.sqlite3")

@st.fragment(run_every="2s")
def view():
    with closing(connect(db_path)) as db:
        runs = [row[0] for row in db.execute("SELECT run_id FROM iot_events GROUP BY run_id ORDER BY MAX(received_at) DESC")]
        if not runs:
            st.info("Waiting for MQTT telemetry. Start the subscriber, then the replay publisher.")
            return
        run_id = st.selectbox("Replay run",runs,key="run")
        rows = db.execute("SELECT * FROM iot_events WHERE run_id=? ORDER BY received_at,stream_id,sequence",(run_id,)).fetchall()
    results = [(row,json.loads(row["result_json"]),json.loads(row["decision_json"])) for row in rows]
    a,b,c = st.columns(3)
    a.metric("Received records",len(results))
    b.metric("Evidence components",len({row["component"] for row,_,_ in results}))
    c.metric("Early warnings",sum(d["action"]=="early_warning" for _,_,d in results))
    component = st.selectbox("Component",sorted({row["component"] for row,_,_ in results}),key="component")
    items = [(row,r,d) for row,r,d in results if row["component"]==component]
    stream = st.selectbox("Source stream",sorted({row["stream_id"] for row,_,_ in items}),key="stream")
    items = [(row,r,d) for row,r,d in items if row["stream_id"]==stream]
    st.json(items[-1][1]["identity"],expanded=False)
    st.caption("Source time basis: "+items[-1][1]["timing"]["time_basis"])
    latest = {}
    for row,r,d in items:
        latest[(r["task"],r["prediction"]["horizon"])] = (row,r,d)
    st.subheader("Latest observations and predictions")
    st.dataframe([dict(task=r["task"],status=r["status"],observed=r["observation"]["value"],prediction=r["prediction"]["value"],
                       unit=r["prediction"]["unit"],horizon=r["prediction"]["horizon"],horizon_unit=r["prediction"]["horizon_unit"],
                       source_time=r["timing"]["as_of"],action=d["action"]) for _,r,d in latest.values()],use_container_width=True)
    st.subheader("Agent decisions and maintenance recommendations")
    st.dataframe([dict(sequence=row["sequence"],task=r["task"],action=d["action"],reason=d["reason"],
                       prior_action=d["prior_action"],recommendation=d["recommendation"]) for row,r,d in reversed(items)],use_container_width=True)
    st.subheader("Evidence and decision history")
    st.json([dict(sequence=row["sequence"],received_at=row["received_at"],result=r,agent=d) for row,r,d in reversed(items)],expanded=False)

@st.fragment(run_every="2s")
def measurements_view():
    st.subheader("Historical measurement streams")
    with closing(connect(db_path)) as db:
        init(db)
        groups=db.execute("SELECT run_id,stream_id,COUNT(*) AS n FROM iot_measurements GROUP BY run_id,stream_id ORDER BY MAX(received_at) DESC").fetchall()
        if not groups:
            st.info("No measurement messages received yet.")
            return
        options={(r["run_id"],r["stream_id"]):r["n"] for r in groups}
        run,stream=st.selectbox("Measurement source",list(options),format_func=lambda k:f"{k[1]} · {k[0][:8]} ({options[k]} records)",key="measurement_source")
        rows=[json.loads(r["payload"]) for r in db.execute("SELECT payload FROM iot_measurements WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT 500",(run,stream))]
    rows.reverse()
    st.caption(f"{rows[-1]['representation']} · {rows[-1]['clock_basis']} · no new inference")
    channel=st.selectbox("Measurement channel",list(rows[-1]["measurements"]),key="measurement_channel")
    st.line_chart([r["measurements"][channel] for r in rows])
    st.caption("Horizontal axis: replay record order, not a shared physical timeline.")
    st.dataframe([dict(sequence=r["sequence"],source_clock=r["source_clock"],**r["measurements"]) for r in rows[-50:]],use_container_width=True)
    st.json(rows[-1]["provenance"],expanded=False)

@st.fragment(run_every="2s")
def inference_view():
    st.subheader("New frozen-model inference")
    with closing(connect(db_path)) as db:
        init_inference(db)
        groups=db.execute("SELECT run_id,stream_id,COUNT(*) AS n FROM iot_inference GROUP BY run_id,stream_id ORDER BY MAX(computed_at) DESC").fetchall()
        if not groups:
            st.info("No fresh inference outputs yet. Start the inference worker with a verified archive and measurement run ID.")
            return
        options={(r["run_id"],r["stream_id"]):r["n"] for r in groups}
        run,stream=st.selectbox("Inference stream",list(options),format_func=lambda k:f"{k[1]} · {k[0][:8]} ({options[k]} results)",key="inference_source")
        rows=db.execute("SELECT * FROM iot_inference WHERE run_id=? AND stream_id=? ORDER BY sequence DESC LIMIT 500",(run,stream)).fetchall()
    st.caption("New inference from accepted historical measurements; separate from archived model results.")
    results=[(row,json.loads(row["result_json"]),json.loads(row["decision_json"])) for row in rows]
    st.dataframe([dict(sequence=row["sequence"],task=r["task"],status=r["status"],observed=r["observation"]["value"],prediction=r["prediction"]["value"],unit=r["prediction"]["unit"],horizon=r["prediction"]["horizon"],horizon_unit=r["prediction"]["horizon_unit"],action=d["action"],recommendation=d["recommendation"]) for row,r,d in results],use_container_width=True)
    latest=results[0][2]
    st.subheader("Agent reassessment")
    st.caption(latest.get("policy_version","legacy agent v1")+" · advisory only")
    context=latest.get("context")
    if context:
        a,b,c=st.columns(3)
        a.metric("Recent observations",context["window_records"])
        b.metric("Consecutive review flags",context["consecutive_reviews"])
        c.metric("Unavailable observations",context["unavailable"])
    st.write(latest["recommendation"])
    st.json({"model_archive_sha256":rows[0]["model_archive_sha256"],"latest_result":results[0][1],"latest_agent_decision":latest},expanded=False)

@st.fragment(run_every="2s")
def advisory_view():
    st.subheader("Decision & Action Center")
    st.caption("Advisory signal lifecycle · no vehicle control or proof of repair")
    with closing(connect(db_path)) as db:
        modes=db.execute("SELECT DISTINCT mode FROM iot_advisory_state ORDER BY mode").fetchall()
        if not modes:
            st.info("No advisory lifecycle records yet. Start a new replay or inference run.")
            return
        mode=st.selectbox("Evidence mode",[r[0] for r in modes],key="advisory_mode")
        runs=db.execute("SELECT DISTINCT run_id FROM iot_advisory_state WHERE mode=? ORDER BY run_id",(mode,)).fetchall()
        run=st.selectbox("Advisory run",[r[0] for r in runs],key="advisory_run")
        states=db.execute("SELECT * FROM iot_advisory_state WHERE mode=? AND run_id=? ORDER BY stream_id,task,horizon",(mode,run)).fetchall()
        events=db.execute("SELECT * FROM iot_advisory_log WHERE mode=? AND run_id=? ORDER BY recorded_at DESC,stream_id,sequence DESC LIMIT 200",(mode,run)).fetchall()
    current=[(row,json.loads(row["state_json"])) for row in states]
    a,b,c=st.columns(3)
    a.metric("Open signal episodes",sum(s["episode_start"] is not None for _,s in current))
    b.metric("Awaiting data",sum(s["data_gap"] for _,s in current))
    c.metric("Open warning episodes",sum(s["episode_start"] is not None and s["peak"]=="warning" for _,s in current))
    st.dataframe([dict(stream=row["stream_id"],task=row["task"],horizon=row["horizon"],status=s["status"],peak=s["peak"],last_action=s["last_action"],sequence=row["last_sequence"]) for row,s in current],use_container_width=True)
    st.caption("Most recent 200 recorded transitions. A subsided signal does not establish component health.")
    st.dataframe([dict(component=row["component"],stream=row["stream_id"],task=row["task"],source_clock=row["source_clock"],transition=row["transition"],status=row["status"],recommendation=json.loads(row["detail_json"])["recommendation"]) for row in events],use_container_width=True)
    if events:
        st.json(json.loads(events[0]["detail_json"]),expanded=False)

measurements_view()
inference_view()
advisory_view()
st.divider()
st.subheader("Archived model-result playback")
view()
