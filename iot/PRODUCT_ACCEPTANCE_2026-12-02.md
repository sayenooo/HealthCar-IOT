# HealthCar Product — acceptance checkpoint, 2 December 2026

Status: **local software MVP verified on synthetic inputs; physical and classroom acceptance remain open.**

Evidence is the student-provided Windows PowerShell transcripts and browser screenshots in the project discussion. This document summarizes those runs, not a fresh execution or independent inspection of local databases. No credentials, private paths or raw logs are retained here.

## Product test ledger

| Suite | Tests passed | Recorded run |
|---|---:|---|
| Vehicle pilot | 8 | 5357ae3 |
| Product policy | 5 | 5357ae3 |
| Research view | 3 | 5357ae3 |
| Notification lifecycle | 5 | 5357ae3 |
| Vehicle settings | 3 | 5357ae3 |
| External gateway | 5 | 5357ae3 |
| Gateway-only persistence | 1 | 5357ae3 |
| Adaptive regression | 6 | 5357ae3 |
| Contextual agent | 5 | 5357ae3 |
| Offline vehicle preflight | 5 | f800b6a |
| Isolated gateway pipeline | 1 | 822887a |
| Total | **47** | Cumulative across the three runs |

The last gateway pipeline test completed in 6.283 seconds. This is a cumulative count, not a single full-suite run on the final release head. The later gateway-only Windows launcher was visually observed displaying no connected source and unknown health without inventing data; voice playback, mobile layout and exhaustive browser paths are not independently verified.

## API verification

The 5357ae3 bench transcript also showed PRODUCT BENCH PASS, VEHICLE SETTINGS API PASS, EXTERNAL ADAPTER PASS, ADAPTIVE ML API PASS, and DRIVER + SERVICE ROUTES PASS.

| Channel | Synthetic +30 s estimate | Persistence MAE | Regression MAE (displayed) |
|---|---:|---:|---:|
| Battery SOC | 71% | 1.2 pp | 0.000000 pp |
| Motor speed | 2225 rpm | 30 rpm | 0.000000 rpm |
| Inverter temperature | 34 C | 1.2 C | 0.000000 C |
| Coolant temperature | 29 C | 1.2 C | 0.000000 C |
| Charging current | 19 A | 1.2 A | 0.000000 A |

40 deliberately linear synthetic observations per channel at 5-second cadence; eight recent walk-forward origins. A constant voltage signal correctly withheld the estimate. These are functional fixtures, not evidence of generalization or physical fault detection.

The offline preflight accepted 40 synthetic records spanning 195 seconds, with zero sequence gaps and one observed channel per component (5 of 13 supported normalized channels). Eight unobserved channels were explicitly reported. The isolated gateway test exercised adapter ingestion, duplicate handling, invalid units, stale data, scoped advisory and restart persistence in a temporary database.

## Historical research is separate

[28 November full acceptance](FULL_ACCEPTANCE_2026-11-28.md): 8/8 historical source gates and restart parity, 900,033 events, 934,836 model results, 738,838 reference matches and 15,328 notification flags. The product Original ML browser screenshot showed a bounded run in progress (5/8, 744 calculated results, 0 failed at that time); its final 8/8 completion was not supplied. Do not attribute the historical full-run counts to that bounded product run.

[Held-out research metrics](COURSE_EVALUATION.md) preserve source-specific models, comparators, units and limitations. Some methods underperform their baselines. No combined accuracy or physical-failure probability is established.

## Reproduce

From the product checkout on Windows, with the existing Python environment:

```powershell
$Python = "$HOME/Documents/HealthCar-IOT/.venv-iot/Scripts/python.exe"
$env:PYTHONPATH = "$PWD/src;$PWD"
& $Python -m unittest discover -s iot/tests -p "test_product_*.py" -v
& $Python -m unittest discover -s iot/tests -p test_vehicle_pilot.py -v
```

For a synthetic website demo use [PRODUCT.md](PRODUCT.md). For the separate MQTT course demonstration see [course evidence](COURSE_ACCEPTANCE_2026-11-30.md) and [operator rehearsal](COURSE_MANUAL_2026-11-30.md).

## Release gates still open

- Official instructor message contract, shared classroom broker acceptance, timed pitch and video.
- A consolidated fresh test run at the final commit; no current CI result is asserted.
- Authorized real EV exporter, signal semantics, device identity, independent physical data and fault labels.
- Independent prospective forecasting evaluation, production security, transport resilience and safe parked-use enforcement.
- Student verification of academic report, presentation and AI-use disclosure.

No vehicle controls, repair commands, physical health certification or LLM inference are implemented by the product agent. Do not use while driving.
