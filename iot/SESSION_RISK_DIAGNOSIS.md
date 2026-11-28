# Session Risk numerical parity investigation (2026-11-28)

Windows prefix acceptance revision 3501a1d: seven source gates passed (560 measurements, 1660 outputs, 1256 reference matches, restart parity). Session Risk delivered its 12000-event prefix and produced inference records, but the numerical reference comparison failed. Do not count the last source as passed. The original pinned Charging ZIP was independently checked using the original model bundle and separately calculated causal history features for the first 12000 per-post events: 2678 eligible starts; archived probabilities matched exactly in that local batch calculation. This does not establish parity of the Windows incremental adapter.

The new read-only diagnostic uses the already persisted SQLite database, prints the first five numeric mismatches, then reconstructs the first divergent start and compares its inputs with the original hash-pinned feature table. It also reports probability on both feature sets and fresh replay versus persisted output. No tolerance change, no replacement of model outputs, no retry or MQTT publish.

    python -m iot.diagnose_session_risk --db validation-prefix-v2/session_risk/iot.sqlite3 --archive "C:/path/to/HealthCar_Charging_Research_Experiments_Package(2).zip"

The diagnostic has not yet run against the Windows database. Root cause remains open until the divergent features or model outputs are identified.

## Confirmed numerical mechanism

Windows diagnostic: 12000 received events; 2678 results; 182 probability mismatches; maximum absolute difference 0.006383699662360742. At row 18757 (2021-09-01 11:12:37), causal features agree within 1e-12, yet the probability from runtime features is 0.07125628352758874 and the pinned-feature result is 0.0729653579818811.

Independent Linux replay from raw session data and the original model (NumPy 2.3.5) reproduces all 2678 reference probabilities exactly. Perturbing month_sin by one ULP toward negative infinity reproduces the first Windows probability exactly, and reproduces the exact count (182) and maximum deviation across the prefix. All 182 perturbed discrepancies occur in September. This demonstrates the sensitivity of the frozen histogram-gradient-boosting decision boundaries to binary64 calendar features. The actual Windows float hex was not printed, so Windows confirmation still requires a fresh gate.

The IoT runtime wrapper canonicalizes weekday and month sine/cosine values to the original formula's Linux binary64 values, represented by exact hexadecimal constants. This 19-position calendar table uses no dataset or outcomes. Hour and history computations, original model, calibration, thresholds, tolerances and original research runtime remain unchanged. Fresh Windows inference and restart validation are required; old persisted results must not be overwritten. Other platform precision issues outside the tested prefix are not ruled out.
