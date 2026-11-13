# HealthCar — evidence-first remaining work tracker (13 Nov 2026)

**Owner policy:** Keep PR #14 **Draft** and main unchanged. Model/device claims must not exceed source provenance. This is an execution checkpoint, not a declaration that the product is finished.

## Verified vs not yet accepted

| Workstream | Actual established evidence | Next required acceptance | Status |
|---|---|---|---|
| Five original packages | All five ZIP identities and source scopes documented; earlier full 12-step runner passed on an older checkpoint | New latest-PR 12/12 original source run, exact stream SHA/counts and post-run inventory; current most relevant real re-run **failed due to Thermal 900s timeout**, default now increased to 1800 but not yet proven | **OPEN / P0** |
| Battery historical BMW new-input | Eight real original BMW trips, 555 completed windows, 547 exact frozen reference matches, original raw 0.1s source audit | Controlled canonical 3.12 environment; true new independent physical EV with known outcomes | **Historical engineering path PASS; independent science OPEN** |
| Motor-A Paderborn | Twelve original laboratory held-out bearings, 952/952 exact normalized event matches; 371 reviews, 80 bounded notifications | Original raw MAT waveform preprocessing provenance; new independent physical motor/domain | **Historical feature replay PASS; raw/science OPEN** |
| Motor-B PRONOSTIA | Six original held-out bearings, 7532 source records, 7497/7497 exact source-reference forecast event matches, 35 causal unavailables | Recheck raw waveform extraction; canonical 3.12 full original replay; prospective target validation | **Historical feature replay PASS; raw/science OPEN** |
| Inverter source-aware input | Seven original laboratory IGBT sessions actually executed (622 captures); **1,244/1,244** normalized results matched reference, **48 explicit unavailable**, **16 notifications**; original frozen model/session SHA verified | Raw waveform preprocessing provenance; canonical Python 3.12 original ZIP rerun; genuinely independent EV test | **Historical feature replay PASS; raw/science OPEN** |
| Thermal source-aware new input | Strict new-input producer and four-horizon adapter committed (not yet original CLI accepted). **Independent real Thermal ZIP preflight PASS:** 29/29 original SHA-bound members, 4 raw Parquets, 16 model artifacts, 90,579 snapshots, 1,683 sessions and archived model/quality event counts cross-checked without loading models | Fix pre-run GitHub Actions runner allocation (`runner_id=0`/no steps); acquire PyArrow in a proper approved environment; run exact new CLI on original ZIP, compare all event/quality states, then verify long 362,316-result replay | **ARCHIVE INTEGRITY PASS; NEW INFERENCE/CI OPEN / P0** |
| Charging source-aware new input | Existing original charging-current and station-event research runtimes | Separate source/task/clock/entity-adapters, original source/model replay; preserve station vs vehicle identity | **OPEN / P0** |
| Multi-source routing | Common normalized result schema, strict offline runner, source inventory and 5-ZIP checksum manifest | One configuration that routes supported **new source inputs to frozen model**, not merely stored results, across all five source-specific components | **OPEN / P0** |
| G6 robustness | Fail-closed source, SHA, clock and model error tests on several individual runtimes; two-run comparator and optional RSS profiler authored | Two physically separate **successful** latest-branch 5-ZIP runs; compare exact streams; measured RAM/time, recovery/partial-run tests on declared hardware | **OPEN / P0** |
| Independent physical EV science | Historical BMW voltage/source replay and laboratory Motor, IGBT, Thermal, Charging sources; no accepted external EV fault/control benchmark | New **independent** EV cohort with failure/service labels and normal controls; blind holdout metrics, confidence intervals and leakage audit | **BLOCKED ON EXTERNAL DATA / SCIENTIFIC P0** |

## Exact next engineering tasks

1. **Inverter DONE for historical source-feature replay:** archive SHA, seven individual frozen session runs and 1,244 full normalized reference matches recorded in [Inverter evidence](../reports/g5_inverter_new_input_20261113/README.md). Open only raw waveform lineage, canonical environment and external physical EV science.
2. **Thermal producer/runtime code added**, but **original new-input CLI evidence remains OPEN**: local parquet reader unavailable and GitHub Actions did not execute usable logs for run #43380526157. Obtain source-only code with working CI, perform exact original-model source replay, then profile/optimize the expensive existing 362316-result runtime without changing predictions. See [Thermal preflight](../reports/g5_thermal_new_input_20261113/README.md).
3. Implement separate Charging current and technical station-session entry points. A station termination classifier does **not** diagnose an EV battery fault.
4. Rerun **all five original pinned packages** with a new output directory and 1800 s maximum stage time. Require 12/12 status, complete five-stream hash attestations, exact task coverage, source-aware inventory; no partial PASS.
5. Execute a *second independent* five-package run in the **same documented Python/dependency/hardware environment**, then check with `scripts/compare_g5_runs.py` and log actual peak sampled memory/offline wall clock. Only then claim engineering reproducibility.
6. Produce end-to-end example reports for normal, review/notification, missing/broken/out-of-order source records with strict source separation. Cross-component outputs should be **grouped, never merged into one fictitious EV health score**.

## Scientific risk before any final defense

- Historical source replay results are **numerical equivalence** checks, not evidence of external accuracy, real fault recall or deployment suitability.
- Battery selected voltage estimator did not uniformly improve over its own Ridge baseline (reported 1.420 V vs 1.143 V MAE). It must be reported rather than hidden.
- Paderborn selected fusion branch underperformed vibration-only in reported Macro F1 (0.619 vs 0.748). A stronger vibration-only branch is not interchangeable with the frozen fusion runtime.
- Inverter monitoring gain (1.9%), Thermal monitoring gain (2.1%) and Charging current gain (1.54%) each fall below the stated 5% practically useful threshold in their respective source experiments.
- Lab vibration forecasts, IGBT Vce trajectories, CUPRA coolant-temperature forecasts, charging technical termination and BMW pack voltage are **different physical targets/clock domains**, not ten validated fault-diagnosis capabilities.

## One user/professor dependency — do not ask for account access or payment

**Needed to close independent EV validation:** a legally usable dataset (or controlled evaluation by the data holder) containing vehicle pseudonym, timestamped and calibrated pack/thermal/charging operating telemetry, objectively confirmed diagnostic/failure or service-repair incident time and category, comparable *unfailed* matched control vehicles, plus data collection/sampling/unit metadata and documentation of which vehicles/trips were used for model development.

Request **authorization and data contract first**; do not request or share passwords, Chinese phone verification codes, driver names, VINs or other personal identifiers. If raw sharing is restricted, a professor/company can run a frozen signed model and return aggregate confusion counts and subgroup evaluations on their premises. Record train/test independence and event adjudication before reporting accuracy.

This external data is the single item that cannot be reconstructed from the project's original ZIP files or generated synthetically. The assistant can handle code, verification, experiment design, baseline comparisons and documentation with already-approved sources.

**Next honest milestone:** original seven-session Inverter new-input PASS (not yet established at this checkpoint); then Thermal and Charging source adapters; then a fresh true 12/12 G5 run.

### Thermal original archive preflight — 13 November 2026

A new pure-standard-library read-only preflight was independently run on the **actual original source ZIP** and **PASSED** all 29 selected immutable member evidence hashes (including the 16 frozen model members), Parquet framing and historical counts. See [real-package evidence](../reports/g5_thermal_original_zip_preflight_20261113/README.md) and `scripts/preflight_thermal_original_archive.py`. This is an **integrity gate only**; no PyArrow/Parquet row decoding, model deserialization or source-aware runtime occurred. The new source adapter therefore remains **unverified** on the original ZIP. Current GitHub Actions jobs failed before acquiring a runner (`runner_id=0`, empty steps) and even the independent Battery checkpoint failed, so this cannot be assigned to a Thermal test assertion without job diagnostics.

### Additional Thermal original frozen-model interface verification — 13 November 2026

The verified original Thermal ZIP was also safely deserialized locally **after whole-package and member SHA checks**: **16/16** original models loaded and matched CUPRA asset, 10/30/60/120-second horizon, eight-feature input schema, model version, original source commit and valid empirical uncertainty metadata. **14** frozen Random Forest bundles each passed an artificial 1×8 `predict` shape/finite smoke check; the other **2** are persistence bundles. See [actual source artifact validation](../reports/g5_thermal_original_models_20261113/README.md) and repeatable `scripts/preflight_thermal_frozen_models.py` with synthetic tamper tests. This is **model interface evidence only**, *not* the real Parquet→new-input→thermal predictions path. G5 and independent EV fault validation remain OPEN.
