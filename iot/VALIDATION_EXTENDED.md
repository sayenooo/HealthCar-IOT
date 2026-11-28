# M03.2 — full original-source IoT acceptance

The gate in iot.validate_inference now supports all six implemented frozen-runtime feeds. Original archive hashes and historical reference inventories are separate from executed IoT evidence.

| Source | Input rows | Runtime outputs | Archived reference matches | Notifications |
|---|---:|---:|---:|---:|
| BMW | 555 | 555 | 555 | 6 |
| Paderborn | 952 | 952 | 952 | 80 |
| PRONOSTIA | 7532 | 7532 | 7497 | 0 |
| IGBT | 622 | 1244 | 1244 | 16 |
| Thermal | 90579 | 362316 | 169208 | 206 |
| Charging current | 202244 | 404488 | 401693 | 235 |

Targets derive from reports/full_component_check_20261113 (plus source-specific counts). PRONOSTIA has 35 explicit warmup/recovery responses. Thermal has 45683 additional causal forecasts outside the original evaluation subset; these are not independent validation samples. Charging uses the retained 238 trials, not all 313 source recordings. This gate verifies reference result parity and counts; it does not yet compare the separate runtime input-quality logs directly. It does not test NASA SOH or session risk.

Use original archives and the integration environment, start the local broker, set PYTHONPATH as in VALIDATION.md, and run one source at a time:

    python -m iot.validate_inference --source paderborn --archive "C:/path/Motor.zip" --work-dir validation-paderborn
    python -m iot.validate_inference --source pronostia --archive "C:/path/Motor.zip" --work-dir validation-pronostia
    python -m iot.validate_inference --source thermal_grid --archive "C:/path/Thermal.zip" --work-dir validation-thermal
    python -m iot.validate_inference --source charging_grid --archive "C:/path/Charging.zip" --work-dir validation-charging

Large runs require disk space and a compatible environment; the per-subprocess timeout defaults to 7200 seconds and can be overridden. No PASS is written before a complete run, reference comparison, agent notification check and restart parity. No private ZIP is pushed into GitHub. Hosted CI validates contract tests only; full archive-backed MQTT gates remain outstanding.
