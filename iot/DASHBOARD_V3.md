# HealthCar dashboard 3.0

Dark, mint-accented native Streamlit theme. Navigation: Overview, Monitoring, AI Agent, History. The overview contains measured coverage and open signal episode counts, not an invented vehicle health score. Each card navigates to the matching research component. Detail views preserve source/run/task/horizon selection and display the recorded advisory. Telemetry is optional; history retains raw JSON export. Source plots show only observed record positions, never invented values.

Use the existing full acceptance folder and launch from repository root with `python -m streamlit run iot/dashboard.py`. The theme comes from .streamlit/config.toml. Browser zoom should be 100%. No rerun of inference is required.

The previous telemetry plotting bug was corrected on 0d32585; IoT smoke passed on 46141803160 and 46141797321. This redesign requires its own CI and browser acceptance.

## Windows browser evidence — 2026-11-28

User screenshots confirm dark theme, Overview, navigation, Battery and Motor monitoring, Battery and Inverter agent decisions, and Thermal evidence/history on the full acceptance collection. Overview displays 900033 measurement events, 934836 model results, 15328 notifications and 270 open signal episodes. Inverter history shows model_notification, review_continues, reassessing and signal_subsided, followed by a monitoring state. This is an advisory signal lifecycle, not evidence of physical repair.

CI on 0eef69b: both IoT smoke and research integrity passed on push and pull request (46141937648, 46141937628, 46141933192, 46141933159).

Remaining manual checks: expand sensor telemetry and verify the corrected chart renders without errors; download a selected-history JSON file and verify it opens. No new full inference run is required. Screenshots do not demonstrate every possible task/horizon selection or actual file download.

## Final manual checks

The user supplied screenshots of the expanded NASA battery telemetry plot and raw source/provenance table, plus an actual exported healthcar_selected_history.json. The export was parsed in full: 650521 bytes, SHA-256 57b49423b6b2aada42808c6d38bae3dd43fe6b05416c601fc35e16fbf1417453. It contains 132 sequential records (1–132), all NASA_LAB_B0018, lab_soh_forecast, horizon 1 recorded cycle. 5 warmup records request observations and 127 available results continue monitoring. All 132 agent prediction evidence objects match their corresponding result; all are informational only and physical_failure_probability is null. At cycle 132, observation 72.29365958582322 % SOH, prediction 72.08216080403561 % SOH. Export and telemetry manual checks passed. M07.5 browser acceptance is complete for the exercised representative paths, not exhaustive UI permutations.
