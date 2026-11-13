# Real original Battery ZIP — eight latest-branch input CLIs verified (13 November 2026)

## Outcome and precise scope

**New material evidence: real original source/model inference through the actual Draft PR #14 source scripts, not a mock.** The exact branch code from commit \`27b9adbc83b03752b3fc3a2aa42b057396ea055b\` was exported by a source-only GitHub Actions artifact and inspected in the private local research container. The artifact contained only 33 Python/registry source files; **no raw data, model binaries, actual runtime results, private logs or datasets** were uploaded to GitHub. Git blobs for source scripts \`prepare_bmw_verified_input.py\`, \`run_bmw_new_input.py\`, \`bmw_raw_windows.py\`, and \`battery_runtime.py\` matched their GitHub versions.

The separate private original source \`HealthCar_Battery_Completed_Research_Package(2).zip\` matched the frozen **complete archive** SHA-256 \`e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6\`. Both original input preparation and source-aware frozen model inference were actually executed **for all eight historical BMW trip identifiers** through the exact current-branch CLIs:

- \`scripts/prepare_bmw_verified_input.py --original-battery-zip <private ZIP> --trip <trip> --output-dir <new dir>\`
- \`scripts/run_bmw_new_input.py --manifest <generated> --input <generated> --original-battery-zip <private ZIP> --verify-original-raw-windows --output-dir <new dir>\`

The verification was **completed in two phases**: the parent \`verify_bmw_new_input_end_to_end.py\` command exceeded a local execution tool's wall-time budget after completing the first seven trip pairs, so it did **not** emit its own successful \`summary.json\`. The eighth pair (\`TripA24\`) was completed through the same two genuine CLIs separately, **not mocked**. A fresh, read-only all-eight independent audit then reopened the immutable source ZIP, all generated CSVs, full raw-source reconstructions, all eight frozen model entry hashes, all eight JSONL file hashes and the original replay reference, and returned \`passed\`.

**Exact conclusion:** eight actual individual producer + source-verified inference paths PASS, and a separate eight-trip independent audit PASS. **An uninterrupted success exit from the single all-eight original orchestrator has NOT been demonstrated.** Its time budget / resumable execution remains an operational G6 issue.

## Local numeric results

| Original BMW trip | Completed 10-second windows | Frozen predictions matched | Research notifications |
| --- | ---: | ---: | ---: |
| TripA01 | 100 | 99 | 1 |
| TripA03 | 67 | 66 | 0 |
| TripA04 | 41 | 40 | 0 |
| TripA13 | 71 | 70 | 0 |
| TripA14 | 69 | 68 | 0 |
| TripA17 | 66 | 65 | 1 |
| TripA18 | 88 | 87 | 4 |
| TripA24 | 53 | 52 | 0 |
| **Total** | **555** | **547** | **6** |

- All **55,843 original 0.1-second samples** are from eight named historical source trips; the incomplete trailing source bins are not converted into valid completed windows.
- Every submitted mean verified against its exact original SHA-bound raw 10 Hz source and all **seven channels**; no invented data or interpolation.
- Actual source-window records and result JSONL files matched each manifest/runner SHA-256.
- All eight original saved \`status\`/\`review\`/\`notification\` decisions and **547/547** available numeric voltage predictions matched the original immutable saved reference at **absolute tolerance 1e-9 V**, with maximum observed difference \`5.684341886080802e-14 V\`.
- All eight frozen model object SHA-256 values matched the independently read original ZIP's \`EVIDENCE_SHA256.json\`.
- Notification count **6** describes bounded original voltage residual review events, **not battery fault outcomes**.

The local audit created a sanitized private \`existing_audit.json\` with \`status=passed\` and \`original_wrapper_uninterrupted_execution_proven=false\`. Raw source CSVs, per-window predictions, and model binaries were not committed.

## Software and CI boundary

The execution container used **Python 3.13.5**, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, SciPy 1.17.0, joblib 1.5.3. The project's canonical integration environment specifies Python **3.11/3.12**; this local result is exact-source code and original-model evidence but is **not yet a pinned canonical Python 3.12 replay**. Do not silently claim G6 environment equivalence. Further canonical-environment testing remains a separate acceptance checkpoint.

To avoid rerunning expensive inference after a process timeout, PR #14 now contains a read-only \`scripts/audit_bmw_new_input_existing.py\`. It never reruns a model or assumes a passed summary based solely on reported flags. It reconstructs raw windows from the original ZIP, verifies all hashes, and compares all saved reference predictions/decisions. Four local synthetic regression checks passed, including valid single-trip auditing, **self-rehashed prediction tampering**, **self-rehashed fabricated raw CSV means**, and a missing run summary. Latest exact-HEAD GitHub CI must be checked independently before claiming its green status.

Run this audit on previously completed local per-trip results using:

\`\`\`bash
python scripts/audit_bmw_new_input_existing.py \
  --original-battery-zip /path/to/original-battery.zip \
  --existing-run-dir /path/to/existing-per-trip-source-and-scored-folders \
  --audit-output /path/to/fresh-existing-results-audit.json
\`\`\`

This is an **audit of existing data** and reports \`original_wrapper_uninterrupted_execution_proven=false\` even if all eight individual paths pass. Never relabel it as the one-process wrapper acceptance.

## Unclosed gates

- **G5 five-component integration:** Motor, Inverter, Thermal and Charging new-input source-aware adapters are not implemented by this Battery result. A fresh twelve-stage original five-package G5 run remains open.
- **G6 engineering:** canonical Python 3.12 original new-input run, integrated uninterrupted/restartable execution, genuine original-package memory/time measurement and two independent complete five-component runs are not closed.
- **Scientific validation:** historical trip IDs are not proven distinct vehicle VINs. Original replay matching measures numerical consistency, not future-fault recall, a new cohort, deployment suitability or physical EV failure probability. Independent Battery fault/control evidence under issue #6 remains **OPEN**.

**Branch status:** all changes kept in Draft PR #14, no merge to \`main\`.
