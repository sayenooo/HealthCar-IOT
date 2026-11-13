# Charging G5 original source verification — approved 100ms grid, 13 November 2026

**Status: real original-source integrity and decoding PASS; newly committed frozen Charging current model CLIs still require original-package execution/CI before acceptance.**

## Verified original research source, not synthetic

Original 154,200,411-byte private `HealthCar_Charging_Research_Experiments_Package(2).zip` was locally opened and matched the fixed registry SHA-256 `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160`.

Independent complete-member SHA-256 matches against `HealthCar_Charging/EVIDENCE_SHA256.json` were confirmed for the following **five actual archived members**:

| Original member | Verified original SHA-256 |
| --- | --- |
| `data/processed/charging_grid_100ms.parquet` | `e5598a49be5c4584e7c1329a38712ffbb53dc8a7a88cf127e50d1174bf198cd3` |
| `results/monitoring/healthcar_charging_results.jsonl` | `8c7d45fb81d825a46981caf98a0658b3ffc5926d51640c700f6d31ba40558632` |
| `results/monitoring/execution_summary.json` | `e78c6c9be310fd787a3b48511224d2541d886dca2200e9caaeddff35d4ce1532` |
| `results/session_risk/healthcar_session_risk_results.jsonl` | `bca2a17b5405ba7911c61b1a573565e03dbd7b8530b82f7fc6f62edbe00535a7` |
| `results/session_risk/session_risk_model.joblib` | `e059fa5cfb79db8d3535e37a2e5dab5cf8d0cced32bf88ec901b5ec5b79504a5` |

The exact 100ms original preprocessed source Parquet was actually decoded **without PyArrow**, using local bounded Snappy / Thrift implementation (SHA-pinned source only). Real data invariants:

- **237,582 × 17** original decoded preprocessed source grid.
- **313** unique original source trial identifiers.
- The **238** trial IDs present in the original source-bounded archived monitoring event stream correspond to **202,244** grid snapshots, leaving **35,338** snapshots from deliberately excluded original source trials.
- The archived original monitor's `execution_summary.json` declares **200,966** sequential feature rows and **200,727** source-eligible scored comparisons, which must not be confused with the 202,244 original included grid snapshots. The original model current MAE `0.10832630635714177 A` versus persistence `0.11001625487848489 A`; relative improvement **1.536%**, below a 5% practically useful improvement target. Historical archive metrics are not new field fault-validation measurements.
- A held-out source smoke trial `cf63023d81cb5eab` contains **515** real completed 100ms source snapshots at original elapsed `0.9..52.3 s`, with **1,024** original archived normalized monitoring/expectation events. A fresh label-free **30-row chronological prefix** of only trial/time/current/voltage/age/source fields was independently constructed locally; output input CSV SHA-256 `6a398396fc75a9091e4ce5bc27cffb395eefcb6db639aa9246b7577662a27a22`. Its **fold2 frozen joblib** original member SHA-256 verified `5163093cd6f0f9b1dc690ffaba309d8471bfbb0a2d4a5d2a3125c017e5932af1`.

No raw time-series sources, CSV, joblib or 440MB reference result streams were uploaded to GitHub; only source code, documentation, aggregate counts and SHA-256 hashes are included in this commit.

## New input code in Draft PR #14

- `scripts/read_pinned_charging_grid.py`: immutable 100ms original-grid decoder for the exact SHA-pinned source with both dictionary and observed plain float64 Parquet page encoding, no arbitrary Parquet acceptance.
- `scripts/charging_current_source.py`: immutable whole ZIP/grid/member SHA, trial IDs, fold0..3, original 100ms source clock and exact no-label historical prefix checks. Caller cannot invent a new EV, substitute a future target, or retroactively rehash changed sensor fields.
- `scripts/prepare_charging_current_verified_input.py`: export original source verified current/voltage inputs only for one approved original trial, with optional chronological prefix limit.
- `scripts/run_charging_current_new_input.py`: source-bound versioned manifest and frozen joblib SHA, genuine `ChargingCurrentRuntime` (monitoring and +0.1s expectation), bounded-memory fail-closed streaming result file, two task results per accepted snapshot, no global G5/G6 acceptance.
- `tests/test_g5_charging_current_new_input.py`: new synthetic regression/fail-closed tests for no-target leakage, source/clock/manifest tampering, current value edits despite updated CSV SHA, invalid archive/model digests and independent trial state boundaries.
- [Charging source/input runbook](../../docs/G5_CHARGING_CURRENT_NEW_INPUT.md).

**Crucial verification distinction:** the local true original-source decoding and archive-member/model hash checks above are **real**. The just-added branch producer→original frozen `ChargingCurrentRuntime` commands have **not been run on the original ZIP**, so no new-input event stream or archived 1:1 replay outcome has been independently accepted. Synthetic unit tests were committed, but current GitHub Actions jobs remain blocked before runner execution. Mark this as **source-preflight PASS / new current frozen CLI original execution OPEN**, not completed G5.

## Still open

1. Execute the exact current branch's new source producer→frozen runtime on the real source trace, compare every emitted normalized available reference event and quality state.
2. Expand through all **238** accepted original recording trials without mixing trial state or introducing future information.
3. Implement the **separate** station-risk source adapter, with explicit causal completion availability and watermark / no future labels; the original archive's **155,841** test risk events describe reported technical session terminations at Chinese charging posts, **not EV battery component failures**.
4. Complete latest-code strict original five-package G5 12/12 and G6 independent two-run reproducibility; retain independent real EV physical-failure/control labels as an external scientific data gate.

Keep PR #14 Draft, leave `main` untouched.
