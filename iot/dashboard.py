"""Single dashboard for saved-result IoT research playback."""
import os
import json
import streamlit as st
from iot.core import connect

st.set_page_config(page_title="HealthCar IoT", page_icon="⚡", layout="wide")
st.title("HealthCar · IoT")
st.caption("Research replay • Separate source assets • Advisory decisions only")
st.warning("Saved model-result playback, not live raw-sensor inference or a validated whole-vehicle diagnosis.")
db_path = os.environ.get("HEALTHCAR_IOT_DB","healthcar_iot.sqlite3")

@st.fragment(run_every="2s")
def view():
    with connect(db_path) as db:
        runs = [row[0] for row in db.execute("SELECT run_id FROM iot_events GROUP BY run_id ORDER BY MAX(received_at) DESC")]
        if not runs:
            st.info("Waiting for MQTT telemetry. Start the subscriber, then the replay publisher.")
            db.close()
            return
        run_id = st.selectbox("Replay run",runs,key="run")
        rows = db.execute("SELECT * FROM iot_events WHERE run_id=? ORDER BY received_at,stream_id,sequence",(run_id,)).fetchall()
        db.close()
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

view()
