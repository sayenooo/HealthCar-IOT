# M03 — frozen model inference worker

Install the original research integration dependencies in Python 3.12, in addition to iot/requirements.txt. Start the MQTT subscriber, publish historical measurements and copy the printed run_id.

    python -m iot.inference --source bmw --archive "C:/path/Battery.zip" --run-id RUN_ID --once

Supported sources: bmw, paderborn, pronostia, igbt, thermal_grid, charging_grid. Each requires its matching original ZIP. Omit --once to poll continuously. One process per source/run; do not run competing workers. On restart the accepted prefix is replayed and previously stored outputs checked exactly; no state serialization or model retuning occurs.

The worker verifies the complete ZIP and each loaded model hash, verifies accepted source rows against original measurement data, instantiates the original source-bound runtime and persists model results and advisory decisions in iot_inference separately from iot_events (saved-result playback). No fabricated measurements or copied predictions are used as inference inputs. This is historical streaming, not live physical sensors. Source index is held in memory; large dataset performance is not benchmarked.

NASA SOH and Charging Session Risk inference are not implemented in this worker yet. The latter needs a separate causal completion/start history feed. Hosted CI cannot access the original ZIP archives; contract fixtures exercise storage only. Actual frozen-model execution and MQTT-to-inference parity require the original archives and compatible research environment.
