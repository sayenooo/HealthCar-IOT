# M10 — course MQTT action loop

Opt-in sidecar over fresh-inference records in iot_inference. Start alongside inference for live forwarding; forwarding a completed run is only transport rehearsal. Original model outputs and restart parity are unchanged.

## Provisional local contract

Local trusted Mosquitto, QoS 1, no retained messages. Topics: healthcar/course/v1/{run_id}/event, decision, action, approval_request, ack. Deterministic message IDs, receiver verifies order, plan membership and digest, commits receipts before ACK. Sender advances durable cursor only after all stages are acknowledged. One sender/receiver per run with stable databases. No authentication, TLS, or signed approvals; not for untrusted brokers. Hashes are integrity checks, not authentication. The actual instructor contract is still required.

Low/medium actions are recorded advisory messages. High-risk simulated ticket requests are pending only, never accepted on the action topic. No real tickets, physical controls or approval execution yet.

## Local commands

Use the existing verified environment with PYTHONPATH set to the repository and src. Start Mosquitto. Use a fresh run ID, and initialize the inference database with the existing inference worker first.

    python -m iot.course_loop receiver --db course-receiver.sqlite3 --run-id RUN
    python -m iot.course_loop sender --db iot.sqlite3 --run-id RUN

Replace RUN with the same inference run ID, and iot.sqlite3 with the actual inference database path. Use --once only to forward an already completed run. Inspect course_receipts and course_sender_cursor. Keep prior full acceptance evidence untouched.

## Tests

    python -m unittest discover -s iot/tests -p test_course_loop.py -v

Set HEALTHCAR_MQTT_E2E=1 to run the broker test. It uses a contract fixture, not a trained model. A full fresh archive-backed live demonstration with the sidecar and a classroom contract test remain separate acceptance gates. M11 will add operator approval.
