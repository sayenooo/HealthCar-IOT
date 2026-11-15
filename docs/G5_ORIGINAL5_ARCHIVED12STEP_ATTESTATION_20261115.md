# G5 source archive identity + archived 12-stage evidence reattestation (15 Nov 2026)

**Status: ARCHIVED_SOURCE_AND_RECEIPT_CROSSLINK_VERIFIED — NOT CANONICAL G5/G6 ACCEPTANCE.**

A new independent read-only Python standard-library audit, executed on real 15 November container-mounted originals from the owner's HealthCar Library, recovered the five **actual** original research packages and the 12 November saved 12-stage evidence ZIP. The executed independent verifier and ten tests, plus output JSON, are available as a user conversation artifact `HealthCar_G5_ORIGINAL5_12STEP_INDEPENDENT_AUDIT_20261115.zip`. The artifact contains neither original research ZIPs nor trained model binaries. Nothing was trained or silently merged by this audit.

## Five real ZIPs: freshly SHA-256-hashed and full CRC-checked

| Source | Bytes | SHA-256 | ZIP members |
| --- | ---: | --- | ---: |
| Battery | 7,210,931 | `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6` | 75 |
| Motor | 20,889,153 | `d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472` | 118 |
| Inverter | 3,310,545 | `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343` | 55 |
| Thermal | 191,321,749 | `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4` | 67 |
| Charging | 154,200,411 | `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160` | 96 |

**All 5/5 known pinned whole-ZIP SHA256 matched** and **all 411 ZIP member CRC checks passed** (no corrupt member). The original files were read-only.

## Independent cross-link of actual Nov-12 compact historical G5 evidence ZIP

Input `HealthCar_G5_12step_Evidence_2026-11-12.zip`, freshly SHA256 `46e544d288ce6407269350dd0bb9577ebfd9a26076822c60401f15c6acb21d59`; full ZIP CRC PASS.

Four preserved JSON receipts were independently parsed and cross-linked: `runner/summary.json`, `demo/summary.json`, `runner/interface_audit.json`, `runner/adapted/summary.json`.

* All **12 saved stage receipts** listed the canonical stage names with `status=passed` and `exit_code=0`.
* Each of the five source package hashes matched both saved runner/demo manifests and the freshly rehashed physical original ZIP.
* Five saved runtime stream SHA256 strings matched between runner and demo receipts. Runtime counts: Battery **555**, Motor **8,484**, Inverter **1,244**, Thermal **362,316**, Charging **560,329**.
* Six saved adapted/interface stream records agreed on SHA256 strings, event counts, per-task counts, available/unavailable totals. Total **776,301** events agreed across both saved reports.
* Safe status flags `fully_integrated=false`, `ev_component_acceptance_changed=false` remained intact.
* Local Python 3.13.5 isolated **10/10 pytest PASS**, including eight adversarial mutated report variants (stage failure, pinned ZIP mismatch, drifted runtime hash, acceptance overclaim, wrong count, etc.) that were rejected.

## Evidence boundaries — do not inflate

The compact Nov-12 evidence ZIP contains **receipts only**, not the original runtime JSONL bytes: the five stream SHA strings were *cross-compared between archival reports* and **not newly recalculated from the absent streams**. The recorded original Nov-12 execution ran on **Python 3.13.5**, whereas the **current canonical G5 pinned workflow requires Python 3.12**.

The Nov-14 user's `HealthCar_g5_two_runs_009` **private saved tree was not available**, so this is not PR #32's reattestation of those real two runs. No new 12-stage original-source model inference was executed on the Nov-15 audit host. GitHub Actions runner allocation (Issue #18) is still blocked.

This verifies the source identity and **historical receipt cross-consistency**, not current integration acceptance, physical-EV fault validation or live deployment:

```json
{"g5_full_acceptance":false,"g6_independent_ev_acceptance":false,"independent_physical_ev_validation":false}
```

**Next:** independent rehash of original `HealthCar_g5_two_runs_009` saved component/runtime streams using PR #32 verifier under pinned Python 3.12, plus functional G5/G6 fault-injection/partial-run checks. Keep this PR **Draft**.
