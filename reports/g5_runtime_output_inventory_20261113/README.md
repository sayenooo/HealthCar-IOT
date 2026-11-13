# G5 second engineering increment — verified task/clock/source post-run inventory

**13 November 2026** — scope: an engineering test of the post-run summarization program, not a new study of physical battery faults or a new full-source component inference run.

## What was implemented

- `src/healthcar/runtime_inventory.py`: validates the parent offline research runner's 12-step success, original five source-package SHA-256 declarations and all five nonempty normalized `*_runtime_results.jsonl` files.
- Each result is round-trip verified through the actual `healthcar.component_result.v1` adapter, including expected task, source identity, target, unit, horizon, event probability versus physical failure risk, original research-only scope and unavailable semantics.
- Monotonic clock ordering is checked only within a given original asset/session/clock/task/horizon. Observations from unrelated physical EVs, lab battery cells, bearings, IGBT devices and charging-post sessions are **never stitched into one imaginary EV**.
- The program emits five file hashes **as consumed**, status/notification counts by component/task/evidence domain, bounded redacted research-only examples and readable Markdown. It never recomputes alerts or runs a model.
- `scripts/report_verified_runtime_outputs.py`: separate CLI for an already completed five-component runner `--work-dir`, writing a strictly fresh `--output-dir`.
- `docs/RUNTIME_OUTPUT_INVENTORY.md`: command, integrity limits and scientific constraints.
- `tests/test_runtime_inventory.py`: unmodified prior source-event representative fixture data wrapped in **synthetic successful-runner metadata** to test all five input streams, cross-source clock isolation, deterministic output, safe no-overwrite, existing-input immutability, invalid schemas/risks/tasks/times, fail-closed results and preserved positive-notification semantics (the last positive alert is deliberately synthetic).

## Verified checks

GitHub Actions `Research integrity checks` on Python **3.11**, Python **3.12**, and the pre-existing separate Battery checkpoint: **3/3 PASS** on the code branch. This CI step uses **fixture-derived inputs**, not the user's private five original model/data ZIP packages. The historical real full five-component twelve-step run was independently verified on 13 November in [earlier engineering checkpoint](../full_component_check_20261113/README.md); this PR did **not** repeat that expensive full model execution.

No artificial EV-wide health score, physical failure probability, repair instruction, source identity collision or new claimed model metric was created.

## Remaining limitation and real next step

The old 12-step runner has package and code hashes plus saved frozen-model replay evidence, **but its summary does not cryptographically bind every later runtime JSONL byte**. This command hashes every file as consumed and validates each semantic record, but does not itself prove the file came from the prior runner if it was manually swapped for another equally valid result. The report explicitly discloses this.

To close **G5**, route trusted source raw windows/capture features/models through each existing source-bound runtime via **one scenario manifest and command**, followed by a full-data verification and a combined source-aware report. Then G6 engineering can test dropped/out-of-order inputs, time gaps, stale data, inference exceptions, recovery and runtime throughput. Independent Battery EV validation remains a **separate scientific blocker**.

**All claims remain `fully_integrated=false`, `ev_component_acceptance_changed=false`, `battery_g6_accepted=false`.**
