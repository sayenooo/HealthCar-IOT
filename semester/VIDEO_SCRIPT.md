# Project video — draft narration and shot list

Target: approximately 5 minutes (confirm any instructor-specific video duration).

1. **Problem and goal (0:00–0:35).** "HealthCar combines Internet of Things and artificial intelligence to support inspection decisions for electric-vehicle-related signals. The goal is a reproducible advisory workflow, rather than autonomous vehicle control."
2. **Architecture (0:35–1:20).** Show the course diagram. Explain historical virtual sensors, MQTT, subscriber validation, SQLite, frozen ML inference and the contextual agent.
3. **Data and detection (1:20–2:05).** Explain separate physical assets, held-out splits, thermal forecast comparison and charging-code confusion matrix. Mention the motor forecasting baseline was better and that warning counts are not fault labels.
4. **Agent and tools (2:05–2:50).** Show the current-health, bounded-history and prediction tool outputs, evidence reason and risk-tagged proposal. Explain the deterministic policy is not an LLM.
5. **End-to-end demonstration (2:50–4:15).** Show actual fresh live replay using the bounded acceptance procedure that passed on 30 November; do not claim a fresh pass if it fails. Follow correlated event/decision/action IDs and receiver ACK. Approve one simulated ticket, reject another, dispatch and show committed receipts. If only historical or fixture evidence is available, explicitly label it.
6. **Safety and conclusion (4:15–5:00).** Explain no real vehicle commands, missing-data abstention, human approval and research limitations. Show repository and AI-use disclosure after student verification.

Recording checklist: readable screen text, no passwords/student IDs/private data, microphone test, captions if possible, actual output rather than fabricated screenshots. Confirm whether the instructor wants the video uploaded to the course platform instead of GitHub.
