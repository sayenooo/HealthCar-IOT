# Motor-B / PRONOSTIA — actual original-source G5 new-input evidence (13 Nov 2026)

**Result: verified historical laboratory replay, 6/6 bearings PASS.** In the private local environment, the **actual new** `prepare_pronostia_verified_input.py` and `run_pronostia_new_input.py` from Draft PR #14 were executed using the original SHA-pinned Motor ZIP `HealthCar_Motor_Research_Experiments_Package(2).zip`. Original archive SHA-256: `d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472`. The original private ZIP, model objects, source data, raw inputs, and per-record outputs were **not** published to GitHub.

Both producer and scoring script were obtained from GitHub's source-only CI artifact for commit `36626d87`; the exact two source Git blob SHAs were unchanged at `d4e489b1`. The **actual new read-only** `audit_pronostia_new_input_existing.py` at `d4e489b1` independently re-read source tables, generated CSVs/manifest hashes, six frozen model identities, output JSONL SHA-256, and all normalized saved reference events in the original ZIP. Its local `status` was **`passed`**.

| Original PRONOSTIA laboratory bearing | Actual source records | Scored results matching original reference | Explicit unavailable | Frozen selected model |
|---|---:|---:|---:|---|
| Bearing1_1 | 2,801 | 2,791 | 10 | persistence |
| Bearing1_2 | 871 | 866 | 5 | ridge |
| Bearing2_1 | 911 | 906 | 5 | persistence |
| Bearing2_2 | 797 | 792 | 5 | random_forest |
| Bearing3_1 | 515 | 510 | 5 | persistence |
| Bearing3_2 | 1,637 | 1,632 | 5 | random_forest |
| **Total** | **7,532** | **7,497 / 7,497** | **35** | **Six frozen artifacts** |

All **7,497 full available result objects** matched the original archived normalized reference to absolute numeric tolerance `1e-9`, with no missing expected original events. The 35 unavailable outputs represent causal six-record warmup (five per bearing) and an extra five after one `Bearing1_1` clock discontinuity; none were invented negative diagnoses.

**Execution limitation:** an original combined six-source attempt was interrupted by the local per-call limit while the heavier `Bearing3_2` Random Forest was running. That bearing was rerun separately with the same pinned-source commands and completed, followed by a fresh all-six read-only audit PASS. **No one-process uninterrupted six-bearing orchestrator PASS is claimed.**

**Environment limitation:** the original private source execution was performed in local Python 3.13.5 with NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, SciPy 1.17.0 and joblib 1.5.3. CI passing on Python 3.11/3.12 does **not** establish a canonical Python 3.12 original-archive run.

**Scientific scope:** these are six accelerated laboratory bearings, NOT six EV traction motors. Forecast horizon is nominally +300 seconds for a *vibration indicator*, not RUL or fault probability. The input contract authenticates **published completed-record features**, not reconstruction from underlying raw vibration waveforms. Agreement with archived predictions demonstrates reproducibility, **not independent predictive accuracy**. `fully_integrated=false`, `g5_full_acceptance=false`, and `g6_independent_ev_acceptance=false` remain. Five-component integration and independent physical fault/control evidence are open.

Reproduction: [Motor-B new-input docs](../../docs/G5_PRONOSTIA_NEW_INPUT.md), and the read-only original-source audit `scripts/audit_pronostia_new_input_existing.py`. Never publish the private run's raw source or model data.
