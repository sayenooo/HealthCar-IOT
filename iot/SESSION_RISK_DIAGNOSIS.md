# Session Risk numerical parity investigation (2026-11-28)

Windows prefix acceptance revision 3501a1d: seven source gates passed (560 measurements, 1660 outputs, 1256 reference matches, restart parity). Session Risk delivered its 12000-event prefix and produced inference records, but the numerical reference comparison failed. Do not count the last source as passed. The original pinned Charging ZIP was independently checked using the original model bundle and separately calculated causal history features for the first 12000 per-post events: 2678 eligible starts; archived probabilities matched exactly in that local batch calculation. This does not establish parity of the Windows incremental adapter.

The new read-only diagnostic uses the already persisted SQLite database, prints the first five numeric mismatches, then reconstructs the first divergent start and compares its inputs with the original hash-pinned feature table. It also reports probability on both feature sets and fresh replay versus persisted output. No tolerance change, no replacement of model outputs, no retry or MQTT publish.

    python -m iot.diagnose_session_risk --db validation-prefix-v2/session_risk/iot.sqlite3 --archive "C:/path/to/HealthCar_Charging_Research_Experiments_Package(2).zip"

The diagnostic has not yet run against the Windows database. Root cause remains open until the divergent features or model outputs are identified.
