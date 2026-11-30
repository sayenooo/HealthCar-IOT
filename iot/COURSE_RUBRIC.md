# IoT + AI course rubric alignment (2026-11-30)

Source: instructor slides supplied by the student. This is a work plan, not a grade or acceptance report.

| Criterion | Points | Evidence / next gate |
|---|---:|---|
| Working end-to-end loop | 25 | Historical sensor replay and MQTT ingestion verified previously. Still need event -> agent -> action publication and receiving-side acknowledgement on broker. |
| Agent quality and safety | 20 | Existing deterministic contextual agent and SQLite evidence. M09 adds callable read tools and risk-tagged action proposals. Pending: durable approval enforcement and execution tests. |
| Data and detection | 15 | Compile original held-out model metrics, false alarms and limitations per task. Reference parity is not accuracy. |
| Demo, pitch, documentation | 15 | Prepare a three-minute non-engineer demo and clean setup reproduction. |
| Contract compliance | 10 | Obtain actual shared classroom contract (topics, payload, broker/auth and namespace); validate unchanged integration. |
| Project Presentation | 10 | Existing PPTX; record video explaining each part after changes. |
| Understanding and AI use | 5 | Prepare code walkthrough and truthful AI-use statement. |

## M09: tool adapter

`iot/agent_tools.py` provides get_component_health, get_sensor_history (bounded summary), get_prediction and deterministic action proposals with correlation identifiers. No stored inference decisions or model thresholds change. High risk refers to a simulated maintenance-ticket workflow, not physical failure probability. Early warning remains informational and never waits on ticket approval. M09 does not publish messages or execute approvals.

Tests: `python -m unittest discover -s iot/tests -p test_agent_tools.py -v` with PYTHONPATH=src:. on Linux or src;. on Windows.

## Next acceptance gates

M10: run-scoped event/action MQTT transport, receiver acknowledgement, retry/idempotency, and real broker end-to-end test. M11: authenticated/local operator approval, reject and restart tests, no high-risk execution without approval. M12: held-out evaluation table. M13: classroom contract (not provided on these slides). M14: final report, video and three-minute demo. Keep prior full acceptance artifacts unchanged.

No physical vehicle controls or autonomous repair claims. Do not report new gates as passed until executed.
