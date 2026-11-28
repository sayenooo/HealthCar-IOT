# M06 — Unified dashboard

From repository root, with the existing IoT subscriber running and PYTHONPATH configured:

    python -m streamlit run iot/dashboard.py

One sidebar selects evidence mode and component. The overview displays counts for all five components, with no combined vehicle health score. Select one source/run and model task/horizon for monitoring, predictions, agent decisions, lifecycle events and evidence export. Historical measurements and new inference are separate from archived-result playback. Scatter charts use record sequence to avoid implying interpolation across gaps or synchronized asset clocks. Missing values remain missing. Source time, units, model horizon and source identity are retained. The overview covers all recorded runs in the selected mode; detailed charts are limited to the latest 300 records and lifecycle history to 100 transitions. Manual refresh is the default; five-second refresh is optional.

The UI reads the existing SQLite output tables and does not issue vehicle commands or mutate model results. Schema initialization may create missing tables. No synthetic health values or fallback forecasts are shown. Legacy records may have no lifecycle state. Automated Streamlit AppTest covers empty state, historical-measurement-only state and archived-result navigation with the repository's original replay excerpts. Full archive-backed inference and browser visual acceptance remain separate outstanding gates. Large archive dashboard performance is not benchmarked.
