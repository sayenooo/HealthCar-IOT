# HealthCar dashboard 3.0

Dark, mint-accented native Streamlit theme. Navigation: Overview, Monitoring, AI Agent, History. The overview contains measured coverage and open signal episode counts, not an invented vehicle health score. Each card navigates to the matching research component. Detail views preserve source/run/task/horizon selection and display the recorded advisory. Telemetry is optional; history retains raw JSON export. Source plots show only observed record positions, never invented values.

Use the existing full acceptance folder and launch from repository root with `python -m streamlit run iot/dashboard.py`. The theme comes from .streamlit/config.toml. Browser zoom should be 100%. No rerun of inference is required.

The previous telemetry plotting bug was corrected on 0d32585; IoT smoke passed on 46141803160 and 46141797321. This redesign requires its own CI and browser acceptance.
