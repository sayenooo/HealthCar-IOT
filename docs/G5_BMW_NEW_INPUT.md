# G5 increment — first new-input BMW completed-window adapter (research only)

**New command:** `scripts/run_bmw_new_input.py`. This differs from
`run_g5_offline_scenario.py`: it accepts a **new user-supplied CSV of
completed 10-second window means**, runs the **existing frozen BMW voltage
model** for exactly one permitted historical trip identity, and emits newly
computed normalized `healthcar.component_result.v1` results. It does not
compare/copy saved results and does not fit or retune any model.

**Important provenance distinction:** although the **original source/model ZIP**
is verified against the repository's exact original Battery SHA-256, a
caller-supplied CSV is **not authenticated as a faithful aggregation of the
original BMW 10 Hz source data**. Its bytes and schema are verified, but the
declared `source_git_blob_sha`, trip and `source_window_sample_count=100`
are still caller assertions. Therefore this command is a **source-scoped
engineering demonstration**, not a fresh physical-EV field transfer, a
scientifically new evaluation cohort or an EV health diagnosis. The output
contains `input_means_raw_sample_provenance_verified=false` and
`g5_full_acceptance=false`.

## Supported exact input

Only Battery `voltage_monitoring` for one of the eight pinned BMW source
trip identifiers (`TripA01`, `TripA03`, `TripA04`, `TripA13`,
`TripA14`, `TripA17`, `TripA18`, `TripA24`) is allowed. The original
asset identity remains `BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID`: **no VIN is
known**. Do not reuse this source ID for a new vehicle.

The UTF-8 CSV header **in this exact order** is:

```csv
asset_id,trip_id,window_end_s,source_window_sample_count,current_a,soc_pct,battery_temp_c,ambient_temp_c,speed_kmh,accel_mps2,voltage_v
```

Every row declares 100 raw samples aggregated into a completed 10-second mean.
The adapter **does not prove** this aggregation; that requires a separate
hash-verified 10 Hz source-to-window preprocessing stage. The original elapsed
clock is seconds after trip start, aligned to completed 10-second windows.
The battery runtime handles valid warmup, missing measurements, invalid/duplicate
source clocks and original notification cooldown. No global clock conversion,
future target, caller-supplied lags, or battery-failure probability is accepted.
Blank/non-numeric sensor fields produce `unavailable` from the existing
runtime, never a zero-risk diagnosis. Wrong source identity, invalid CSV shape,
wrong sample-count assertion, unknown schema/units and unauthorized trip/model
stop the batch before any output is allocated.

Field units: `current_a=A`, `soc_pct=percent`, `battery_temp_c=degC`,
`ambient_temp_c=degC`, `speed_kmh=km/h`, `accel_mps2=m/s2`,
`voltage_v=V`. `window_end_s` uses `trip_elapsed_seconds`.

## Versioned manifest

Create a JSON manifest with **exactly**:

```json
{
  "schema_version": "healthcar.g5_bmw_completed_window_input.v1",
  "component": "battery",
  "task": "voltage_monitoring",
  "asset_id": "BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID",
  "trip_id": "TripA01",
  "time_basis": "trip_elapsed_seconds",
  "source_git_blob_sha": "f03f283b51ab4bbdf6980f2d27eebd8251b0ed54",
  "source_window_representation": "caller_submitted_completed_10s_means",
  "input_sha256": "REPLACE_WITH_ACTUAL_64_CHARACTER_LOWERCASE_SHA256_OF_CSV_BYTES",
  "original_package_sha256": "e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6",
  "units": {
    "window_end_s": "trip_elapsed_seconds",
    "current_a": "A",
    "soc_pct": "percent",
    "battery_temp_c": "degC",
    "ambient_temp_c": "degC",
    "speed_kmh": "km/h",
    "accel_mps2": "m/s2",
    "voltage_v": "V"
  }
}
```

The shown manifest is a **template**, not a valid executable SHA until
`input_sha256` is replaced with the actual digest. The only supported model
ZIP is the exact original
`HealthCar_Battery_Completed_Research_Package(2).zip` (the basename itself
may differ if **the bytes match**). No untrusted `joblib` is loaded: the
adapter first hashes the **whole original ZIP**, checks the exact
`results/models/<trip>.joblib` entry against the archived
`EVIDENCE_SHA256.json` and then deserializes it. Use only project-owned,
approved packages; joblib objects are executable Python serialization, so a
caller-controlled model archive is unsafe.

## Execute

```bash
python -m pip install -r requirements-integration.txt
python scripts/run_bmw_new_input.py \
  --manifest /path/to/new_input_manifest.json \
  --input /path/to/new_completed_windows.csv \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --output-dir /path/to/new_bmw_input_run
```

`--output-dir` must be new. All input/manifest/model prechecks and inference
complete **before** it is created. The output is a local/private
`battery_new_input_results.jsonl` plus a bounded aggregate `summary.json`
with source/package/model/stream digests, available/unavailable counts and
research-only notifications. Do **not publish** raw rows or identifiable
measurements. A model exception or invalid declaration aborts the run and does
not create a completed output directory.

## Reproducible original-source preparation (recommended)

You can generate the exact versioned CSV and JSON manifest directly from the
pinned original BMW research archive, without editing a SHA-256 manually:

```bash
python scripts/prepare_bmw_verified_input.py \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --trip TripA01 \
  --output-dir /path/to/brand-new-prepared-bmw-input

python scripts/run_bmw_new_input.py \
  --manifest /path/to/brand-new-prepared-bmw-input/manifest.json \
  --input /path/to/brand-new-prepared-bmw-input/completed_windows.csv \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --verify-original-raw-windows \
  --output-dir /path/to/brand-new-bmw-results
```

The preparation step verifies whole-ZIP SHA-256, the original trip's Git-blob
hash, source dimensions and sample clock, checks the original model file against
the original package's evidence SHA, computes the **100-sample means using the
original research binning**, and independently rechecks every exported window.
It discards incomplete end-of-trip bins. Outputs are local/private:
`completed_windows.csv`, `manifest.json`, and
`input_generation_summary.json`. The second command **rechecks** the source
ZIP and recalculates each submitted mean before running the original frozen
model; preparation alone is not inference.

This is a reproduction of **historical source inputs**, not a new independently
collected EV dataset. The actual vehicle VIN remains unverified; no physical
fault labels or independent scientific acceptance are obtained.

## Optional original BMW raw-source attestation

The adapter now supports a stricter run mode:

```bash
python scripts/run_bmw_new_input.py \
  --manifest /path/to/new_input_manifest.json \
  --input /path/to/new_completed_windows.csv \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --verify-original-raw-windows \
  --output-dir /path/to/brand-new-source-verified-bmw-run
```

This flag **reconstructs source windows from the original raw BMW trip CSV
inside the same SHA-256-pinned Battery ZIP**. It verifies the raw member's
original Git blob SHA-1 and recorded raw row count; the required source
columns; complete finite numeric measurements; 0.1-second unique sample
clock starting at zero; original 10-second `floor((t+1e-6)/10)` binning;
exactly **100 raw samples for every accepted completed window**; and the
current CSV's submitted means for **all seven signals**, their source clock
and strictly increasing window order. Submitted values must match independently
recalculated source means within **absolute 1e-9 / relative 1e-12**. A gap
is allowed if the original runtime treats it as a new warmup episode.

The source audit runs **before deserializing the frozen model**. Any absent,
altered, re-ordered, incomplete or mismatched window aborts without creating an
accepted output. With this flag and successful verification, the result reports
`input_means_raw_sample_provenance_verified=true` and a separate
`raw_source_window_audit` with counts and tolerances. Without the flag, the
original field is **false** and raw audit is null: the submitted CSV's own
SHA-256 is not a proof of its sensor lineage.

**Critical scope boundary:** this checks exact **historical BMW** measurements,
not a new physical EV, external independent test, or current vehicle telemetry.
Source trip identity is verified against its approved recording bytes, but the
real vehicle VIN and independence from training are not thereby established.
The model's evaluation can still be in-sample for the selected trip: do not
interpret source verification as model predictive accuracy, anomaly-fault
recall, or `g5_full_acceptance`. The general source router for the other
four components remains unimplemented.

## What is tested and what is not

The unit tests are explicitly **synthetic**. The source-preparation
end-to-end regression builds an artificial original-style ZIP, generates
completed windows plus a versioned manifest, then passes the CSV through the
actual BMW runtime with a **mocked frozen model**; it does not load the private
original model in CI. The raw source reconstruction
tests use generated 0.1-second CSVs and deliberately corrupt the input mean,
raw Git blob, clock, source length, or completeness; they do not stand in for
an original privately held BMW source package.  They verify a real invocation
of `BMWVoltageRuntime` with a frozen persistence stub, warmup, available
result, bounded research notification, missing-sensor recovery, duplicate and
reversed clock behavior, exact task/asset/source/unit restrictions, CSV SHA,
fresh output, model exception fail-closed, and a separately generated
**synthetic ZIP** to exercise whole-package/model-evidence checks. They do
**not** claim the original Battery ZIP was executed in CI or that the
synthetic windows came from an EV.

**G5 still open:** valid real caller-supplied windows must be derived from the
pinned primary-source raw data by a trusted preprocessing pipeline before
claiming input-source provenance. Then extend the same source-aware
design to Motor, Inverter, Thermal and Charging, preserving their different
asset/session histories and feature/input boundaries. Finally complete
full original five-package G5 12/12 and G6 replay/performance demonstration.
Independent physical EV validation remains separate.


## Complete original-source Battery acceptance: all eight trips

A separate bounded command now connects **both** new CLIs on **all eight**
original research trips, then checks the emitted new-result JSONL against the
original saved `battery_monitoring_replay.csv` reference:

```bash
python scripts/verify_bmw_new_input_end_to_end.py \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --output-dir /path/to/brand-new-bmw-acceptance-directory
```

For each original trip this script executes the *actual* source CSV producer,
the new input adapter **with `--verify-original-raw-windows` enabled**,
compares original-source attestations and output-file SHA-256, then requires
exact warmup/available statuses and notification/review decisions plus
prediction and observed voltage agreement at absolute tolerance `1e-9 V`.
The loop refuses to report overall PASS if **any** of the eight originals
fails. The report is an aggregate local `summary.json`, and private
per-trip inputs/results/logs stay in the fresh output folder: **do not upload
that folder to GitHub**.

This verifies end-to-end *historical-source engineering reproducibility*, not
new independent cars or verified faults. Do not confuse the eight original
source trip identifiers with eight distinct VINs.

**Evidence boundary as of 13 Nov 2026:** A private local test independently
reconstructed all eight original CSVs (55,843 raw rows, 555 complete 10s
windows), loaded their exact frozen model artifacts and compared 547 scored
predictions with archived reference to `1e-9 V`, including six matching
research notifications. That direct original-code/model test is NOT the same
as a run of this new orchestration command. The new command has synthetic CI
orchestration tests. Its first genuine full eight-trip execution using the
new CLI remains to be recorded separately.


## Latest original ZIP execution checkpoint — actual branch CLIs (13 November)

[Full eight-trip original-source execution and independent audit](../reports/g5_bmw_original_new_input_e2e_20261113/README.md) supersedes the older statements above that the new CLIs had not yet been executed on the original private archive. Exact source-only code from GitHub commit \`27b9adbc\` was run against the immutable original Battery ZIP, with original raw-window attestation enabled.

**Confirmed:** all eight historic trips completed **both** new-input producer and model runtime commands; 555 windows were verified against the actual 0.1s source, 547/547 available original frozen predictions and all status/notification decisions matched immutable reference; six research notifications. A separate source/model/file-hash re-audit of those eight actual outputs **PASSED**.

**Operational limitation:** the single initial all-eight parent command was interrupted after seven source/model pairs due to the local tool wall-time limit. The final trip was run separately with the same branch commands. A local read-only audit established complete eight-trip evidence; **no uninterrupted original parent-command PASS** is claimed. The new read-only \`scripts/audit_bmw_new_input_existing.py\` can verify existing per-trip outputs and fail closed on modified CSVs or prediction streams:

\`\`\`bash
python scripts/audit_bmw_new_input_existing.py \
  --original-battery-zip /path/to/original-battery.zip \
  --existing-run-dir /path/to/previous-eight-trip-run \
  --audit-output /path/to/new-audit-summary.json
\`\`\`

The observed run used Python **3.13.5** and frozen original scientific package versions; the canonical documented Python 3.11/3.12 runner environment still needs its own acceptance check. Neither original historical replay nor the new audit is an independent real-EV fault dataset, a full multi-component G5 integration, or G6 scientific acceptance.
