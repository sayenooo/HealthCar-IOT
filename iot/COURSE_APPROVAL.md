# M11: human-in-the-loop (local demonstration)

A high-risk proposal is a simulated maintenance-ticket request, not a physical diagnosis or vehicle command. Warnings are independent and never wait for approval. The local operator records an approve/reject decision in the receiver DB. Decisions are immutable through the interface; rejected requests cannot be dispatched. Approved execution is accepted on MQTT only if it matches the unconsumed local approval exactly. The receiver atomically stores execution receipt and consumes approval; duplicate message IDs are idempotent.

Use the M10 receiver and sender, with a fresh inference run. In a separate local PowerShell session (same environment and PYTHONPATH):

    $env:HEALTHCAR_COURSE_RECEIVER_DB = "C:/path/to/course-receiver.sqlite3"
    $env:HEALTHCAR_COURSE_RUN_ID = "YOUR_RUN_ID"
    python -m streamlit run iot/course_operator.py --server.address 127.0.0.1 --server.port 8504

Open localhost:8504. Enter operator name, review evidence in the existing dashboard, give a reason, approve or reject. Click Dispatch approved simulated tickets. The existing course receiver must be running with the same database and run ID. The CLI alternative is python -m iot.course_approval list/approve/reject/dispatch --db PATH --run-id ID (choose one command; decisions also require --action-id, --operator, --reason).

Local operator name is an audit label, not authenticated identity. This is a trusted localhost demo with OS-controlled file access, not a production security boundary or shared classroom authentication scheme. Never expose the UI or anonymous broker to an untrusted network. No real maintenance request is sent. The classroom contract, archive-backed live demo, broker approval dispatch test and manual browser rehearsal remain open. Test with unittest discovery in iot/tests.
