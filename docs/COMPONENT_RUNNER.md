# One-command offline component verification

All five HealthCar components now have execution code in this repository. This runner verifies their separate research results against the original, pinned packages. It does not connect to a car, train a new end-to-end model, merge source identities, or close Battery/whole-vehicle acceptance.

## Setup and run

Use Python 3.11 or 3.12 in a dedicated environment:

```bash
python -m pip install -r requirements-integration.txt
python scripts/run_component_checks.py \
  --packages-dir /path/to/original-zips \
  --work-dir /path/to/new-healthcar-check
```

`--work-dir` must not already exist. The command makes isolated working copies and leaves the ZIPs unchanged. Allow disk space for the extracted data/models and regenerated result files. The default timeout is 900 seconds per verifier; change it with `--timeout SECONDS`. Dependency installation may need a network connection; the verification command uses local files only.

Put these five **original** packages directly in `--packages-dir`:

| Component | Required package |
|---|---|
| Battery | [Completed research package](https://chatgpt.com/library?file_id=libfile_f0e30c7a1d20819184a2915578d6f296&account_id=personal) |
| Motor | [Research experiments package](https://chatgpt.com/library?file_id=libfile_31b87ff4e9788191ae2e9106cd4ea66f&account_id=personal) |
| Inverter | [Completed research package](https://chatgpt.com/library?file_id=libfile_a78f151b18888191acdfab7fff633fd4&account_id=personal) |
| Thermal | [Research package](https://chatgpt.com/library?file_id=libfile_2c27cf51749c8191a77940a0db0e80e8&account_id=personal) |
| Charging | [Research experiments package](https://chatgpt.com/library?file_id=libfile_8ff3b5ae5f1081918290d83cf977cd60&account_id=personal) |

These links require access to the owner's project files. Exact archive hashes and filenames are in [research_packages.json](../components/research_packages.json). Renaming a ZIP is allowed; changing its contents is rejected. Missing or altered packages fail before extraction or execution. Do not replace these trusted archives with unreviewed model files.

## What runs

1. Verify all five archive SHA-256 hashes and extract to a new directory, rejecting path traversal and symbolic-link members.
2. Overlay repository execution scripts, protocols and source metadata onto the isolated copies. Inverter, Thermal and Charging retain original import hashes in their `IMPORT_PROVENANCE.json` files; subsequent Inverter, Thermal and Charging changes are recorded there too; their model modules create output folders only when training is explicitly run. Motor runs the repository verifier and model functions. Battery runs the repository's saved-replay verifier and current streaming implementation.
3. Verify Battery's eight frozen BMW-trip replays and its [measurement-to-result runtime](BATTERY_RUNTIME.md); Motor's saved features/results and its [feature-to-result runtimes](MOTOR_RUNTIME.md); Inverter's execution and [capture-feature runtime](INVERTER_RUNTIME.md); Thermal's export and [causal snapshot runtime](THERMAL_RUNTIME.md); Charging's monitoring and session-risk branches plus its [source-bound runtime](CHARGING_RUNTIME.md). Existing verifiers may reconstruct features and fit small comparison models to check selection, but the launcher does not invoke a full training pipeline or source fetch.
4. If every component verifier succeeds, audit the six result streams together for common interface invariants while keeping their source domains separate. A failed component blocks this step.
5. If the interface audit succeeds, apply the [task-aware result adapter](COMPONENT_RESULT_API.md), checking observation timing, task/unit/horizon semantics, unavailable inputs and the charging probability definition. A failed interface audit blocks adaptation.

The Battery stage is the historical BMW replay, not NC2023 validation. NC2023 checkpoint checks remain in the existing CI job. The lab Battery output stream is checked structurally; this runner does not rerun all NASA/CALCE experiments. Component-specific preparation/ingestion scripts are imported for reproducibility but are not invoked by the runner.

## Outputs and status

- `summary.json`: each step's status/exit code/log, exact package hashes and repository code hashes. `fully_integrated` remains `false`; `ev_component_acceptance_changed` remains `false`.
- `logs/`: separate verifier logs, including any failure traceback.
- `battery_replay.json`: measured-window replay and runtime-to-reference comparison.
- `battery_runtime_results.jsonl`: results computed directly from the eight trips through the bound Battery runtime.
- `motor_replay.json` and `motor_runtime_results.jsonl`: frozen Motor feature-to-result comparisons and newly computed results, including warmup/recovery.
- `inverter_replay.json` and `inverter_runtime_results.jsonl`: frozen IGBT capture-feature replay, both normalized task results and comparison evidence.
- `thermal_replay.json` and `thermal_runtime_results.jsonl`: causal temperature assessment and 30/60/120-second forecasts, archived available-result matches and separate input-quality verification.
- `charging_replay.json` and `charging_runtime_results.jsonl`: signed-current expectations/assessments and session termination-code probabilities, with independent raw-history reconstruction.
- `interface_audit.json`: field/quality inventories for all six saved streams.
- `adapted/summary.json` and `adapted/examples.json`: task-aware normalization checks and bounded examples; full normalized streams are opt-in through the standalone adapter CLI.
- `packages/`: isolated working copies with regenerated verification reports and exports.

Exit code 0 means all twelve engineering steps passed. A failed/timed-out verifier yields a failed summary and exit code 1. Invalid arguments, missing packages or an existing work directory are rejected with exit code 2. Other extraction/filesystem failures also stop execution; absence of a successful summary is not a pass.

The output audit checks selected invariants rather than a complete task-level semantic schema. In particular, laboratory Battery `observed` is current measured SOH, while other forecasts leave future observations null. Charging session risk is a technical termination-code probability, not physical EV failure probability. Future live adapters must preserve these meanings explicitly.

## Verified checkpoints

**12 November — Python 3.12/3.13 cross-version verification:** [full 12-step equivalence evidence](../reports/g5_cross_python_replay_20261112/README.md) confirms 12/12 PASS in both interpreters and exact matching SHA-256 for all five new normalized runtime streams. Original five archives, model parameters and source domains are unchanged; G6/EV acceptance remains open.

**12 November — completed twelve-step offline run:** [G5 replay evidence](../reports/g5_full_replay_20261112/README.md) confirms all 12 step exit codes 0 against the five original hash-pinned ZIPs. The run used Python 3.13.5 rather than the documented Python 3.11/3.12. It produced all five normalized runtime streams, recorded and checked their SHA-256 values, and generated a bounded [source-aware research demo](RESEARCH_DEMO.md). This is separate-source research verification; `fully_integrated=false` and EV-component acceptance is unchanged.

The 12 November Charging extension adds `charging_runtime` as the twelfth configured check; see [Charging evidence](../reports/charging_runtime_20261112/README.md). This checkpoint reruns Charging verification and the root suite. It does not claim a completed full twelve-step run; the previous complete eleven-step checkpoint remains below.

The 12 November Thermal extension adds `thermal_runtime`, bringing the workflow to eleven checks; see [Thermal runtime evidence](../reports/thermal_runtime_20261112/README.md). Allow a longer timeout, for example `--timeout 1800`, when replaying all per-snapshot frozen forest predictions on slower machines.

The 11 November Inverter extension adds `inverter_runtime`, bringing the workflow to ten checks; see [Inverter runtime evidence](../reports/inverter_runtime_20261111/README.md).

The Motor extension adds `motor_runtime` as a separate ninth step; see [Motor runtime evidence](../reports/motor_runtime_20261107/README.md).

The earlier 7 November extension adds the task-aware adapter as step eight; see [adapter verification](../reports/result_adapter_20261107/README.md).

On 6 November 2026 the common launcher completed all seven steps successfully, processing 776,301 saved events. The root suite passed 120 tests. See [runner evidence](../reports/component_runner_20261106/README.md) and the earlier [interface/replay audit](../reports/integration_20261106/README.md).

CI continues running the root suite on Python 3.11/3.12 plus the separate Battery development checkpoint. The archive-dependent full runner was executed locally; CI does not have access to these private package downloads. Source data, fitted models and large generated results are not added to Git.

