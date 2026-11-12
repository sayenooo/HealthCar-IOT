# G5 cross-Python replay equivalence — 12 November 2026

**Decision: PASS — the complete 12-step offline research runner was independently completed under both Python 3.12.16 and Python 3.13.5, using the same five pinned original research ZIPs. Every normalized runtime JSONL is byte-for-byte identical across interpreters.**

## Evidence and controlled scope

| Evidence | Python 3.12.16 | Python 3.13.5 |
|---|---|---|
| Twelve ordered runner steps | 12/12 PASS, exit 0 | 12/12 PASS, exit 0 |
| Five SHA-256-pinned source archives | MATCH | MATCH |
| Root runner status | `passed` | `passed` |
| Bounded research demo generated | `research_demo_ready` | `research_demo_ready` |
| Runtime JSONL output | Five files match exactly | Five files match exactly |
| Legacy interface and result-adapter audit | 776,301 saved events, PASS | 776,301 saved events, PASS |
| Full integration and EV acceptance | Remain **false** | Remain **false** |

Both runs used identical pinned NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0, joblib 1.5.3, pyarrow 26.0.0 and xlrd 2.0.1. Python 3.12 environment was assembled separately, not by using Python 3.13 interpreter aliases. No model retraining or threshold selection was performed.

The Python 3.12 runtime checked the existing task-aware runtime streams, isolated original source domains, frozen model references and missing-input semantics. It did **not** combine unrelated vehicle/charger/bench assets into a single EV.

## Exact matching SHA-256 across both Python versions

| Component | Runtime records | SHA-256 (same for Python 3.12 and 3.13) |
| --- | ---: | --- |
| Battery | 555 | `133e9687b1aee7089f20785174cf24b3daeed9e3453dc72696eaec8c10b370a3` |
| Motor | 8,484 | `1d37f81d8b042e7eaef8ada128aeebead86085a22c81085478b159639b26db9e` |
| Inverter | 1,244 | `27a712f29eceb331b57fa6b3259562bd2a74eac4d56d9d4b0f40d05ca687cd3f` |
| Thermal | 362,316 | `d74d92472a8cf3de563d034f65596ec879c98de0d7799529975320c1bf0799dc` |
| Charging | 560,329 | `0211a3fe390df350a1ef592b8f5e67e115c8a7cd0bed38d719f6305b9adeca8b` |

**Total: 932,928 runtime records.** Records are not independent EVs or labeled physical failures; they include separate tasks, time horizons, and unavailable input states.

## Confirmation sequence

1. Verify all five original ZIP SHA-256 values against `components/research_packages.json`.
2. Run `scripts/run_component_checks.py` in Python 3.12.16 with a fresh working directory and the same pinned original ZIPs (completed successfully).
3. Check 12 named step statuses/exit codes and the successful manifest containing five `runtime_stream_sha256` values (completed successfully).
4. Build `scripts/build_research_demo.py` from that checkpoint; verify no source cross-merging, missing digest, or invalid output (completed successfully).
5. Compare SHA-256 values from Python 3.12 and the previous independent Python 3.13.5 run; all five exact matches (completed successfully).
6. The legacy interface audit and result adapter each passed on 776,301 saved events, as designed, and are separate from the newer normalized runtime streams.

## Interpretation and open work

This proves **exact reproducibility of these frozen offline component results across the two tested Python versions**, not that the models are valid for all EVs or support a live connected-vehicle maintenance recommendation.

- `fully_integrated=false` and `ev_component_acceptance_changed=false` are unchanged.
- Battery validation on genuinely independent physical-EV anomalies and service outcomes remains **open**. See [the independent-data audit issue](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/6).
- Motor/Inverter transfer to EV hardware; Thermal cooling-fault labels; Charging unseen-station/physical EV validation; owner-facing live operation and G6 scientific acceptance remain **open**.
- Keep the five domains separate and avoid any claims of fully validated vehicle diagnosis or failure probability.

Earlier evidence: [first complete twelve-step run on Python 3.13](../g5_full_replay_20261112/README.md) and the [archived-package digest audit](../pinned_archive_audit_20261112/README.md).
