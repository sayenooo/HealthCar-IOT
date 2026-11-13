# Real original Battery ZIP: raw-window + frozen inference evidence (13 Nov 2026)

**Evidence provenance:** Original private ChatGPT Library file
`HealthCar_Battery_Completed_Research_Package(2).zip` was read into the
current research container for a **read-only** local independent check. No raw
CSV, fitted model file, VIN, trip source rows, or full inference results were
committed to GitHub. This is original-source **Battery only**, not the five-ZIP
G5 scenario, not the latest branch's end-to-end new-input CLI execution, and
not independent field EV validation.

## Package and verification method

- Entire original ZIP SHA-256 matched frozen `components/research_packages.json`:
  `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6`.
- All **eight BMW raw source CSV** contents matched their source-specific Git
  blob SHA-1 identifiers from `components/battery/scripts/fetch_sources.py`.
- All **eight original trip `.joblib` model objects** matched their
  `results/models/<trip>.joblib` SHA-256 values within the original ZIP's
  `EVIDENCE_SHA256.json`, before deserialization.
- Raw encoding/format: Latin-1, semicolon separator, exact selected channel
  labels, finite numeric conversion, grid first time 0 and 0.1-second adjacent
  differences. Recomputed complete windows with the original
  `floor((source_time_s + 1e-6)/10)` bin and exactly 100 samples.
- Loaded the original verified frozen `joblib` estimators and predicted on
  the same original complete-window input feature columns. Compared **only
  scored predictions** with the separately archived
  `results/battery_monitoring_replay.csv`. No label/threshold tuning was
  performed. All comparisons used **absolute tolerance 1e-9 V and rtol=0**.

| BMW trip | Original 0.1s source rows | Complete 10s windows | Scored predictions compared | Frozen selected model | Exact reference agreement (abs 1e-9 V) |
| --- | ---: | ---: | ---: | --- | --- |
| TripA01 | 10,090 | 100 | 99 | context_ridge | PASS |
| TripA03 | 6,706 | 67 | 66 | context_ridge | PASS |
| TripA04 | 4,124 | 41 | 40 | context_ridge | PASS |
| TripA13 | 7,160 | 71 | 70 | context_ridge | PASS |
| TripA14 | 6,946 | 69 | 68 | context_ridge | PASS |
| TripA17 | 6,687 | 66 | 65 | electrical_ridge | PASS |
| TripA18 | 8,808 | 88 | 87 | random_forest | PASS |
| TripA24 | 5,322 | 53 | 52 | random_forest | PASS |
| **TOTAL** | **55,843** | **555** | **547** | **8 frozen artifacts** | **547 / 547** |

Maximum absolute difference across the 547 scored predictions was about
`5.68434e-14 V`, below the specified `1e-9 V` tolerance. Exactly eight
initial windows were not compared as scored estimates (first warmup window
per trip). The dropped partial raw samples sum to 343, intentionally excluded
because they do not form completed 100-sample windows.

## Newly implemented engineering path in Draft PR #14

- `src/healthcar/bmw_raw_windows.py`: optional raw source attestation,
  exact known trip, ZIP/source hash, 0.1s grid, complete 100-sample bins, all
  seven source means to `1e-9` abs and `1e-12` relative tolerance,
  sorted/nonduplicate input windows, no model deserialization.
- `scripts/run_bmw_new_input.py --verify-original-raw-windows`: opt-in
  source check **before** the original frozen model is loaded; a mismatch
  fails without generating accepted output. Without the flag, the inputs are
  declared but not independently raw-source verified.
- `scripts/prepare_bmw_verified_input.py`: builds a versioned CSV + manifest
  from the immutable original ZIP, checks all generated completed windows
  against its source records and creates only local/private files.
- Synthetic test suites check source corruption, wrong means/clock,
  incomplete windows, generated manifest/CSV compatibility and stateful
  Battery runtime with a synthetic model. **Those CI fixtures do not
  substitute for an execution of the new CLIs against the private ZIP.**

## Limitations and next steps

**These are the original historical eight source trips, not eight proven
independent EV VINs**. Agreement with the saved results means correct replay,
not measured model generalization or fault-event precision/recall. The
selected original model is not necessarily the strongest studied baseline,
and voltage residual flags are not adjudicated battery faults.

To close the next engineering checkpoint, execute **the exact latest-branch
two-command producer + `run_bmw_new_input --verify-original-raw-windows`**
on the pinned original ZIP and record its complete summary and result-stream
checksum. CI also must be green for the latest exact head. Only then broaden
source/asset/session-specific new input routing to the remaining four
components. Full five-package G5 12/12 and G6 independent physical-EV
scientific acceptance remain **OPEN**.
