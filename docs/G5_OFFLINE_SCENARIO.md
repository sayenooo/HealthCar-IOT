# G5 — one-command five-component pinned OFFLINE research scenario

**Scope:** A practical engineering launcher that runs the project's existing five component source/model verification workflows **and then** produces the separate source-aware research report. This is a single command for a **fixed set of five originally verified research packages**, **not** arbitrary live vehicle data, end-to-end same-car diagnosis, independent EV fault validation, or an EV-wide health score.

The launcher is `scripts/run_g5_offline_scenario.py`. It builds directly on the already established `scripts/run_component_checks.py` and the new `healthcar.runtime_inventory`. It does **not** train new production models, change model thresholds or permit an arbitrary user-supplied executable.

## 1. Run

Install the [pinned integration dependencies](../requirements-integration.txt) with Python 3.11/3.12. Obtain all five source/model packages from the same original approved archives listed in [the existing runner guide](COMPONENT_RUNNER.md); do not use arbitrary substitute ZIPs.

```bash
python scripts/run_g5_offline_scenario.py \
  --manifest examples/g5_offline/scenario.json \
  --packages-dir /path/to/five-original-zips \
  --output-dir /path/to/a-brand-new-g5-run \
  --timeout 1800
```

The output directory **must not already exist** and must not be inside the source ZIP directory. Five component archive SHA-256s are verified **before creating the output directory**. The original runner checks archive integrity a second time before unpacking. The exact five source package digests are frozen in [the scenario file](../examples/g5_offline/scenario.json) and checked against [the project's original package registry](../components/research_packages.json).

`--timeout` is the maximum **per original verifier stage** in seconds, between 1 and 1800. A separate outer deadline prevents an indefinitely blocked verifier. The entire execution can be computationally expensive and requires the full original source archives/model files locally; the small CI tests cannot reproduce those full conditions.

## 2. What actually executes

```text
scenario.json (strict source package, asset type, task and clock declarations)
    |
    v
source archive SHA-256 verification (five packages, no output yet)
    |
    v
existing 12-step offline component runner
    |-- original source-bound Battery runtime verification
    |-- Motor bearing runtime verification
    |-- Inverter IGBT runtime verification
    |-- Thermal CUPRA runtime verification
    |-- Charging current + session-event runtime verification
    |-- saved interface and legacy adapter checks
    |
    v
separate post-run source-aware inventory of five real runtime JSONL streams
    |
    v
summary.json, runtime_report/summary.json, runtime_report/report.md
```

The manifest names each of five components, source package SHA-256, expected runtime-output filename, research-supported task list, physical asset types and **original clock bases** (lab discharge cycles, trip elapsed seconds, source event timestamps, etc.). It cannot instruct the launcher to score new external cars, merge identities, choose different hyperparameters or run shell commands.

**Task execution scope matters:** the task registry and strict manifest recognize `lab_soh_forecast` as valid Battery laboratory research, but the original twelve-step runtime stream executes only BMW `voltage_monitoring` for Battery. The strict G5 scenario therefore reports `tasks_not_executed_by_scenario.battery=["lab_soh_forecast"]` and requires exact observed task coverage for the other source-bound runtime tasks. A missing required task or an injected laboratory SOH record now invalidates the overall run, even if the stream itself is correctly hashed. This is five component **research paths**, not eleven independent executed runtime pathways.

A failed, missing, changed or reordered source component declaration blocks the run. **Every emitted runtime JSONL stream must match the original runner's self-recorded SHA-256, exact byte size and result count**; missing, altered, silently deleted or reordered valid records fail the new strict G5 scenario. A legacy runner without all five stream attestations is rejected, even if its twelve steps declare PASS. Every downstream normalized event must agree with `healthcar.component_result.v1`. It preserves source-local elapsed/time/cycle and original available/unavailable/notification semantics. BMW trips, NASA laboratory cells, Paderborn bearings, IGBT devices, CUPRA observations and charging stations **remain distinct**. Grouping by component is a presentation convenience, not one physical EV.

## 3. Files and failure recovery

The new output directory contains:

- `summary.json`: status, original scenario digest, source-package SHA-256, code stage, per-component result counts and hashes of files consumed. `status=passed` means the existing **twelve-step offline research verifier** plus the follow-up runtime inventory both succeeded. **It does not close the broader full G5 / independent Battery G6 scientific gates**.
- `component_run/`: the original runner's complete local analysis folder, unpacked source/model data, verifier outputs and logs (may contain raw source data; **do not publish this directory**).
- `runtime_report/summary.json` and `runtime_report/report.md`: original task-specific source-separated counts, scoped research review notifications, and bounded redacted result examples.
- `logs/component_verification.log`: local original runner output; inspect on failures.

On a nonzero verifier return, missing runtime stream, failure in source/task/clock semantics or timeout, the top-level report stays `status=failed` with `do_not_consume=true`. An interrupted process may leave an incomplete run folder; **absence of a complete passed summary means failure**, and retrying must use a **new** output directory. Never interpret partial logs as a successful result.

The command does not send any telemetry to an external host. It operates on locally provided original packages. No automatic upload to GitHub, no external communication, no changes to the model package ZIPs and no forced merge of branch changes.

## 4. Evidence and limitations

- The earlier full **twelve-step original-source verification** was documented separately in [the previous checkpoint](../reports/full_component_check_20261113/README.md).
- This PR's GitHub CI uses the existing **15 recorded representative source-event examples** (of which **14** are emitted by the synthetic G5 fixture runner; the laboratory SOH record is deliberately excluded) wrapped inside **synthetic 12-step runner results** to test the launcher and downstream report. Unit tests explicitly mock the heavy full runner; **CI passing does not prove a new full five-package inference run**.
- The launcher uses the original runner rather than yet implementing an arbitrary per-source live input/router abstraction. It therefore demonstrates a one-command **pinned offline research execution path**, not a deployment-grade streaming inference service.
- The Battery reference SOH remains a **laboratory cell** task; charging risk is a **coded technical-termination event**, not physical EV failure. Source-state and model-provenance limitations of the original components remain.

**First narrow new-input increment:** [G5 BMW completed-window adapter](G5_BMW_NEW_INPUT.md) now accepts a new versioned CSV input, binds a pinned original Battery model ZIP, and invokes the real stateful BMW voltage runtime. This is **not** part of the five-package original replay command; it is a separately exercised, BMW trip-specific development adapter. Submitted completed means are not independently authenticated against the raw 10-Hz primary measurements; it does not validate a new EV, live sensor input, lab SOH or the other four components. Do not mark full G5 complete because of this bounded increment.

**Research flags stay**: `fully_integrated=false`, `g5_full_acceptance=false`, `g6_independent_ev_acceptance=false`. To finish the full G5 goal, demonstrate this one-command scenario against the five original packages and add a truly configurable **source-input-to-frozen-model scenario router**, appropriate input quality/recovery tests, and an original hardware workload/latency profile. Scientific Battery G6 remains dependent on separate independent field health outcomes.


## 5. G6 two-run offline reproducibility audit (new)

After completing two **separate** real original-five-ZIP G5 runs using the
same frozen manifest, source packages and code, compare them without re-running
models or exposing individual source records:

```bash
python scripts/compare_g5_runs.py \
  --first /path/to/first-completed-run \
  --second /path/to/second-completed-run
```

The checker is **read-only**. Both directories must contain independently
successful strict G5 reports, 12-step original-verifier attestations and
source-separated post-run inventories. It rehashes **all five actual emitted
JSONL streams** and checks their exact record counts and byte sizes against
the original runner bindings, inventory and top-level G5 report. It also
checks the frozen five source package checksums against the repository
registry and the original code SHA-256 map, exact Python version **and the actually installed versions** of NumPy, pandas, SciPy, scikit-learn, joblib, PyArrow and threadpoolctl. If the old runner lacks dependency-version evidence, the comparison fails closed, even when streams match. It does not
compare absolute log paths or the runner summary byte hash between distinct
runs (those can differ because paths differ).

Results and command exit codes:

- `matched` (exit **0**): same source/manifest/code/Python provenance and
  **identical bytes for all five output streams**. This is a bounded
  engineering replay comparison, *not* a scientific validation.
- `different` (exit **1**): same provenance, but one or more source-separated
  streams differ. Names of affected components are reported; no raw source
  records are printed. Investigate model stochasticity/hardware/runtime.
- `incomparable` (exit **1**): source packages, manifest, code, Python
  or installed ML dependency versions differ, so output differences cannot be attributed to same-source
  reproducibility.
- **Blocked** (exit **2**): invalid, incomplete, tampered or missing evidence,
  or the same directory given twice. Do not treat it as a replay PASS.

The PR's tests exercise this new comparison using independent **synthetic
runner wrappers and the existing 14 task-compatible emitted records from 15 representative source-event fixtures**.
They do not establish two original-five-ZIP reproducible runs. To close
G6 engineering reproducibility, execute two original-package runs on known
hardware, archive local logs/hardware versions privately, and record this
comparison result. This does **not** close G6 independent EV fault validation.


## 6. G6 offline timing metadata (new)

Each original verifier step records `wall_seconds` using a monotonic clock in
`component_run/summary.json`. The top-level `summary.json` records
`execution_wall_seconds_excluding_archive_preflight` (original runner,
post-run inventory and summary creation) and `execution_environment`
(Python version, OS/release, machine architecture and logical CPU count).

These are **offline execution durations**, not individual EV request latency.
The top-level duration deliberately **excludes the initial five-archive
SHA-256 preflight**, so it is not total preparation-to-finish time.
It does **not** measure peak RAM of child model processes or live throughput.
Those G6 measurements remain open until observed in a controlled
five-original-package run. Keep detailed environment and raw source logs local.


## 7. Optional G6 sampled process-tree RAM profile

To collect a measured **sampled** memory trace when the five original archives
are available, first install the optional dependency:

```bash
python -m pip install -r requirements-profiling.txt
python scripts/profile_g5_offline.py \
  --manifest examples/g5_offline/scenario.json \
  --packages-dir /path/to/five-original-zips \
  --output-dir /path/to/brand-new-profiled-g5-run \
  --timeout 1800 --sample-interval 0.1
```

This wrapper runs **exactly the existing G5 launcher** with unchanged original
source/package checks, while sampling the launcher and its visible descendant
processes using psutil. It writes the ordinary G5 result directory plus two
sibling **local/private** files, `<output-dir>.profile.json` (small
sanitized measurements) and `<output-dir>.profile.log` (potentially
sensitive original-run output, **never publish**). All three destinations must
be new. The profile includes the wall time **including original archive
preflight**, RSS sample interval, sample count, maximum simultaneous visible
process count, and **peak RSS across sampled process-tree snapshots**.
A G5 failure, incomplete original runner attestation, or **zero readable RSS samples** leaves the profiling report `status=failed` and `do_not_consume=true`, even if the child process exited zero. A child that exits before PID sampling is treated as missing measurement evidence, not a successful memory profile. **The profiler independently rechecks the entire five-stream G5 report via the same strict reproducibility evidence reader**, including original 12-step summary, package/code/version provenance, all five actual emitted JSONL SHA-256/bytes/counts, inventory and top-level summary. Status flags alone cannot produce `g5_offline_passed`; extra stream rehashing may increase the recorded end-to-end profiling wall time.

**Accuracy limits:** RSS is sampled, not a precise operating-system maximum:
short-lived subprocesses and peaks between samples may be missed, and shared
memory may be counted more than once across processes. This is **not** live EV
latency, per-record throughput, physical failure validation, or a measured
result from GitHub CI. Automated unit tests use fake process trees and mocked
G5 completion; they do not run the original five ZIP packages. To close the
performance checkpoint, capture at least one genuine five-package run on
documented hardware and record the observed results without publishing
original source data.
