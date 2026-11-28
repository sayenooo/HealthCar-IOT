# Windows prefix acceptance — 2026-11-28

Status: all eight source prefixes passed across two Windows runs. This is not an all-source full acceptance or an independent physical EV validation.

Evidence: user-supplied PowerShell acceptance output from 2026-11-28, including source-level counts and restart parity. The original five ZIP SHA-256 checks, dependency imports and local broker TCP preflight passed on the first run. No actual databases or logs are committed here; the report summarizes those supplied outputs.

| Source | Revision | Received | Results | Reference matches | Notifications | Restart parity |
|---|---|---:|---:|---:|---:|---|
| BMW | 3501a1d | 30 | 30 | 30 | 0 | PASS |
| NASA | 3501a1d | 30 | 90 | 75 | 0 | PASS |
| Paderborn | 3501a1d | 30 | 30 | 30 | 2 | PASS |
| PRONOSTIA | 3501a1d | 30 | 30 | 25 | 0 | PASS |
| IGBT | 3501a1d | 40 | 80 | 80 | 0 | PASS |
| Thermal | 3501a1d | 300 | 1200 | 827 | 0 | PASS |
| Charging current | 3501a1d | 100 | 200 | 189 | 0 | PASS |
| Charging session risk | d6a27fb | 12000 | 2678 | 2678 | 155 | PASS |
| Total | mixed revisions | 12560 | 4338 | 3934 | 157 | 8/8 |

All eight source reports used absolute numerical tolerance 1e-9. Of 4338 outputs, 4125 were available and 213 were unavailable; 194 available causal Thermal forecasts lacked archived evaluation targets. Reference matches include archived unavailable results where applicable. The counts do not measure model accuracy or physical failure detection.

## Session-risk correction

The initial session-risk run produced 182 probability mismatches among 2678 results. After the calendar floating-point portability correction (d6a27fb), a fresh 12000-event MQTT run returned 2678/2678 matching predictions, 155 notifications and restart parity. Original model and comparison tolerance were unchanged.

GitHub IoT smoke and research-integrity workflows on d6a27fb succeeded (runs 46116625361 and 46116625368).

## Next gate

From the clean IoT branch and the existing Windows environment, with the broker running:

    $env:PYTHONPATH = "$PWD\src;$PWD"
    .\.venv-iot\Scripts\python.exe -m iot.run_acceptance --packages "$HOME\Downloads" --work-dir validation-full-v1

This omits --prefix deliberately. Targets: 900033 input events and 934836 output records, across eight source gates. It can be resource intensive; the report and per-source logs remain under validation-full-v1. Full acceptance and browser acceptance remain pending. Do not claim these targets as executed results.
