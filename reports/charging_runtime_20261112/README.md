# Charging runtime checkpoint — 12 November 2026

The two source-bound Charging interfaces now issue the shared result contract directly from released current snapshots and explicitly available session history. Frozen models, thresholds and research acceptance are unchanged.

## Observed verification

| Check | Result |
|---|---:|
| Root regression suite | 500 passed, including 78 Charging cases |
| Retained release audit | Passed; 8 frozen evidence files |
| Original monitoring verifier | 43 checks passed |
| Original session-risk verifier | 36 checks passed |
| Controlled recordings / snapshots | 238 / 202,244 |
| Available current results matched | 401,693 |
| Session-history rows independently rebuilt from raw transactions | 441,072 |
| Available session-risk results matched | 155,841 |
| Reported posts / extra single-call comparisons | 92 / 276 |
| Newly computed runtime results | 560,329 |
| Saved-stream interface audit and normalization | 558,812 records passed |

In total, **557,534 archived available results** match. Runtime output also contains **2,795 explicit unavailable results**. Monitoring emitted 235 episode-opening notices; session risk emitted 14,785 notices. Exact metadata/decisions and absolute numeric tolerance `1e-9` were checked. Every input-quality state matched separately; the 1,278 legacy feature-quality records are not treated as model predictions. Every saved session-history feature row matched at `1e-12`, with exact latest-end timestamps.

The two original verifiers ran in a separate extracted copy. Runtime replay read the untouched package after checking 19 source/model/reference hashes. Source archive SHA-256: `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160`. Full runtime JSONL SHA-256: `0211a3fe390df350a1ef592b8f5e67e115c8a7cd0bed38d719f6305b9adeca8b`. Large data, model objects and the generated JSONL remain outside Git.

See [replay summary](charging_replay.json), [representative outputs](runtime_examples.json), and [focused checks/provenance](focused_checks.json). Risk predictions were batched per post, with three additional single calls per post; this is not a claim of 155,841 separate model calls. Source-local timestamps retain their unconfirmed timezone. The retrospective source does not log report availability, so reference replay assumes `reported_at = end`; tests additionally enforce delayed-report exclusion.

## Verification boundary

The launcher now configures **12 steps**, including Charging runtime replay. **A full twelve-step run was not completed in this checkpoint.** The last complete common run is the [eleven-step Thermal checkpoint](../thermal_runtime_20261112/README.md). This report covers Charging, the root suite and the retained release audit. Root CI runs separately on Python 3.11/3.12 plus the Battery development checkpoint; it does not download the original research archives.

The archive-dependent runtime was checked with Python 3.12.14 and the integration dependency versions. The final verifier adds an explicit source import path after the replay; its comparison logic is unchanged. The executed verifier digest and final source digests are recorded separately, and standalone CLI startup and all 500 tests were checked again.

## Meaning and next work

Current A still improves MAE by 1.54%, below the 5% gate. Session B retains its original technical termination-code target and 11.94% Brier improvement over prevalence; all 92 posts were previously seen in training. Neither interface establishes physical EV failure risk, unseen-station performance or live deployment.

Use the [input and state contracts](../../docs/CHARGING_RUNTIME.md). Next, build source-aware orchestration/demo behavior while preserving separate assets, clock bases and unavailable results. Independent Battery EV validation and final whole-vehicle acceptance remain open.
