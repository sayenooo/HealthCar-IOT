# HealthCar IoT — M01 vertical slice

Original research is preserved at the migration baseline 2f27537411fce572514b5ebccc06102b5d5bff6f.
All changes here are isolated under iot/. This initial implementation is a **saved-result playback** pipeline, not fresh inference from raw telemetry.

## Run locally (PowerShell, from repository root)

    python -m pip install -r iot/requirements.txt
    $env:PYTHONPATH = "$PWD\src;$PWD"
    docker compose -f iot/compose.yaml up -d
    python -m iot.subscriber

Open a second terminal in the root; set PYTHONPATH the same way, then:

    python -m iot.replay

Wait for the subscriber READY log before publishing. Open a third terminal and set PYTHONPATH, then:

    python -m streamlit run iot/dashboard.py

The broker is exposed only on localhost; anonymous access is for an isolated local demonstration, never public deployment. Start subscriber before playback; QoS 1 broker acknowledgement does not prove subscriber persistence. Restart a failed replay with a new run ID. SQLite stores accepted results and agent decisions atomically; duplicate delivery is idempotent, conflicting duplicates or gaps are rejected. Subscriber logs rejection; no durable dead-letter queue yet.

## Architecture evidence and gates

| Layer | M01 code | Remaining evidence |
|---|---|---|
| Virtual sensor | Verified historical result excerpts from five components, ten source streams | Raw measurement replay, original packages and source-specific feature windows |
| MQTT | Local broker, topic per component, QoS 1 publisher/subscriber | Broker E2E run, recovery and load tests |
| Data processing | Original task contract validation, sequence and identity checks | Raw feature extraction and preprocessing over MQTT |
| ML | Original model results, 11 task types | Execute existing frozen models on received source measurements |
| Agent | Deterministic observe/analyze/decide/act/reassess with previous decision context | Longer scenario validation; no LLM or physical failure claim |
| Actions | Advisory warnings, requests, recommendations, persistence | Positive alerts on verified original inference outputs |
| Dashboard | Source-scoped results, telemetry observations, predictions and decision history | Interactive browser acceptance and chart improvements |

Source excerpts are sparse and from distinct physical assets, not one synchronized EV. Preserve source clocks and evidence scopes; no vehicle-level score, physical failure probability or direct control. No notification-positive example exists in the bundled source replay. Fabricated test flags only exercise agent logic.

## Tests

    $env:PYTHONPATH = "$PWD\src;$PWD"
    python -m unittest discover -s iot/tests -v

Do not remove Proposed labels from the final architecture until the corresponding acceptance gates are verified. M01 unit tests do not establish real broker delivery or fresh inference.
