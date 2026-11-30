"""Separate localhost Streamlit operator console for the course demonstration."""
import os
from pathlib import Path
import streamlit as st
from iot.course_loop import open_db, init_receiver
from iot.course_approval import requests, decide, dispatch

st.set_page_config(page_title="HealthCar | Operator", layout="wide")
st.title("HealthCar — Human approval")
st.caption("Local trusted operator console. Simulated maintenance tickets only. No vehicle control.")
path = os.environ.get("HEALTHCAR_COURSE_RECEIVER_DB")
run = os.environ.get("HEALTHCAR_COURSE_RUN_ID")
if not path or not run or not Path(path).is_file():
    st.error("Set HEALTHCAR_COURSE_RECEIVER_DB to the existing receiver database and HEALTHCAR_COURSE_RUN_ID.")
    st.stop()
db = open_db(path)
try:
    init_receiver(db)
    entries = list(requests(db, run))
    st.metric("Pending approvals", sum(x["review"] is None for x in entries))
    st.button("Refresh")
    operator = st.text_input("Operator name")
    for entry in entries:
        p, review = entry["proposal"], entry["review"]
        aid = p["action_id"]
        with st.expander("Maintenance request " + aid[:12], expanded=review is None):
            st.write(p["message"])
            st.caption("Action risk: HIGH | Event: " + entry["event_id"][:12])
            if review:
                st.write("Decision:", review["decision"], "| Operator:", review["operator"])
                st.write("Reason:", review["reason"])
                st.write("Simulated execution:", "acknowledged" if review["executed"] else "not executed")
            else:
                reason = st.text_input("Decision reason", key="reason-"+aid)
                a,b = st.columns(2)
                approved = a.button("Approve", key="approve-"+aid, disabled=not (operator.strip() and reason.strip()))
                rejected = b.button("Reject", key="reject-"+aid, disabled=not (operator.strip() and reason.strip()))
                if approved or rejected:
                    try:
                        decide(db, run, aid, "approve" if approved else "reject", operator, reason)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
    if st.button("Dispatch approved simulated tickets"):
        try:
            count = dispatch(db, run, os.environ.get("HEALTHCAR_COURSE_HOST", "127.0.0.1"),
                             int(os.environ.get("HEALTHCAR_COURSE_PORT", "1883")))
            st.success(f"{count} simulated executions acknowledged. Refresh to see status.")
        except (ValueError, RuntimeError, OSError) as exc:
            st.error(str(exc))
finally:
    db.close()
