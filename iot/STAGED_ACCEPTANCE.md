# M07.4 — staged original-source acceptance

The full gate is expensive. First run a bounded causal prefix of each of the eight feeds using actual MQTT, actual SQLite ingestion and original model inference. Prefix validation checks exact source rows, nonempty available reference matches, model flags, advisory notifications and restart parity. It writes prefix_passed, never passed. Initial limits are engineering defaults, not scientifically representative samples. Session risk includes 12000 initial per-post events to permit history warmup; increase the single-source limit if the prefix lacks an eligible start.

PowerShell from a clean checkout of feat/iot-m01-foundation:

    $env:PYTHONPATH = "$PWD\\src;$PWD"
    python -m pip install -r iot/requirements.txt -r requirements-integration.txt
    docker compose -f iot/compose.yaml up -d
    python -m iot.run_acceptance --packages "C:/path/to/original-zips" --work-dir validation-prefix --prefix
    python -m iot.run_acceptance --packages "C:/path/to/original-zips" --work-dir validation-full

Use a new directory for each attempt. Logs and acceptance.json persist errors; no missing dependency or skipped feed is accepted. Source index is bounded for prefix tests, but reference tables and initial source parsing can still be large. Full acceptance is eight feeds and 11 research tasks, not physical EV validation. Prefix testing does not prove full coverage, throughput, fault detection or calibration. 

Local inspection on 2026-11-28 confirmed archived JSONL inventories for Battery (555 voltage and 1848 laboratory SOH), Motor (952 condition and 7497 vibration), IGBT (1244), Thermal (169208 available) and Charging (401693 available current results and 155841 session risks). No IoT execution is claimed from this inspection. The current assistant container lacks Paho MQTT, Mosquitto, PyArrow and Streamlit and cannot resolve github.com; therefore no archive-backed broker prefix or full gate was executed here.
