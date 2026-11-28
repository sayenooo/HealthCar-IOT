# Thermal and Charging virtual sensor adapters

Original ZIPs and embedded Parquet grids must match the repository SHA-256 registry. The adapters retain missing values as JSON null; missingness never becomes zero. Thermal retains per-channel source timestamp and age, and applies the existing pinned ambient clock restoration. Charging retains signed current, voltage, status, temperature, SOC and their ages/source clocks, and only the 238 retained trials. No reference predictions or future labels are transmitted. The 90,579 Thermal rows and 237,582 full Charging grid rows are pinned source inventories, not IoT delivery counts.

Install the research integration environment on Python 3.12 for PyArrow, pandas and thrift. The existing Linux pinned-grid decoder is a fallback if PyArrow is unavailable (requires libsnappy.so.1). From repo root with subscriber running and PYTHONPATH set:

    python -m iot.sensors --source thermal_grid --archive "C:/path/Thermal.zip" --limit 30
    python -m iot.sensors --source charging_grid --archive "C:/path/Charging.zip" --limit 30

Set HEALTHCAR_THERMAL_ZIP and HEALTHCAR_CHARGING_ZIP for the optional archive tests; default hosted CI has no original ZIPs. The contract test is synthetic only. Actual delivery and new model inference are not yet confirmed. Charging session-risk start/completion feeds are still separate work. All five physical evidence domains remain separate.
