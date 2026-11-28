# M02 — historical measurement transport (Battery subset)

The publisher reads repository-tracked BMW completed 10-second measurement windows and NASA laboratory capacity observations. It excludes previous/future labels and model predictions. Original source clocks, identity, CSV line and SHA-256 are retained. These are prepared source measurements, not unprocessed sensor waveforms or live vehicle data.

With M01 subscriber running and PYTHONPATH set:

    python -m iot.sensors --source bmw --limit 30
    python -m iot.sensors --source nasa --limit 30

Measurements use a separate MQTT topic and SQLite table, never treated as predictions. The receiver validates shape and provenance metadata, but does not independently authenticate sender or verify each CSV row. The broker is local only. Fresh model inference, raw feature extraction, additional component adapters, and dashboard measurement view remain pending.

Original frozen model packages are listed in docs/COMPONENT_RUNNER.md; use only verified archives. No fabricated sensor data or inferred cross-asset vehicle identity.
