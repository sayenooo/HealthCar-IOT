# M07.2 — NASA laboratory capacity forecasts

The original Battery package stores selected model names, fit/calibration roles and calibration radii, not fitted NASA joblib artifacts. The worker reconstructs the original fit once from the two designated training cells per held-out cell/horizon, using the hash-verified source and protocol. The test and calibration cells never enter the fit. At inference time only the observed prefix of the selected cell is used, with the original first-capacity normalization and six-observation warmup.

The original 1/5/10 recorded-cycle horizons and illustrative 80% laboratory reference are unchanged. There is no physical EV battery SOH or replacement claim. The result identity is NASA_LAB_<cell>; start new NASA streams after this migration. BMW artifacts remain frozen. The inference mode label is historical, with NASA explicitly using reconstructed original fits; no fitting occurs during step().

    python -m iot.sensors --source nasa --delay 0
    python -m iot.inference --source nasa --archive "C:/path/Battery.zip" --run-id RUN_ID --once
    python -m iot.validate_inference --source nasa --archive "C:/path/Battery.zip" --work-dir validation-nasa

Acceptance inventory: 636 inputs, 1908 results, 1848 archived comparisons, 60 explicit warmup results, zero original notifications. The seven-feed acceptance runner includes NASA. The optional original-archive test needs HEALTHCAR_BATTERY_ZIP and a compatible scientific environment. Hosted CI tests only the source contract unless the ZIP is available. Charging session risk remains outside the runner.
