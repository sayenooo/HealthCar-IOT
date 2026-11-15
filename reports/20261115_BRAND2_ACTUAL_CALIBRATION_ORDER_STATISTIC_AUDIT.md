# HealthCar Battery v11 — actual saved brand2 threshold reattestation (15 November 2026)

**REAL local execution · Python 3.13.5 · development only · external EV fault-label validation: NOT performed.**

The local original frozen processed-only **49-EV** brand2 `old__et` research candidate was previously fitted from the original processed source. Its saved joblib and receipt were re-read **in this session** from the local HealthCar evidence ZIP and independently checked using newly executed Python code. Do **not** mistake this standalone result for executing this PR's newly composed Windows Battery pipeline or frozen canonical Python 3.12 environment.

## Byte-grounded evidence

| Guard | Executed result |
| --- | --- |
| Actual saved candidate model SHA-256 | `6163b7012e19205fbd084d8e5c053d95dad0ee0e125c822b9b8dbcceb9225ae7` |
| Frozen original processed brand2 CSV SHA-256 (receipt pin) | `0005b9f74c46a8cde02d92dbaeb6df2b47edc391157b7a1ad81971e861176092` |
| Original brand2 normal-calibration sorted IDs SHA-256 (recomputed) | `606652997b35be1b3b42dc8ffb9c33731849285a1540f340403011365bb8bfdc` |
| Frozen brand2 development EV count | 49 |
| FIT / normal-only calibration EVs | **37 / 12** |
| Saved calibrated normal-score count and vector hash | **12**; checked against the receipt's binary little-endian IEEE-754 SHA-256 |
| Calibrated `strict >` threshold | **0.6918072529263167** |
| Original empirical 90% order statistic for n=12 | **rank 12 (maximum)** |
| Observed *on these very same calibration vehicles* above threshold | **0 / 12** |
| Saved model unpickled by audit | **No** |
| Independent fault-labelled physical EVs scored | **0** |

The original `develop_profiles_v7.cut` computes `ceil((n+1) * 0.9)`-th sorted normal calibration score. For **n=12** brand2 normals, this is rank `ceil(13*.9)=12`, hence **exact maximum calibration score**, and the original strict `score > threshold` rule *guarantees zero on-calibration alerts*. This is **not** evidence that brand2 achieves FPR ≤10% or any other FPR bound on unseen EVs. Treat such numbers as in-sample calibration arithmetic, not independent validation.

For comparison, the same untouched formula gives rank 54 for brand1's 59 normal calibration EVs (at most 5 of 59 above cutoff if all values are distinct) and rank 30 for brand3's 32 normal calibration EVs (at most 2 of 32); **these are formula-only counts, not measured brand1 or brand3 model results.**

## Actually executed tests

The new standalone read-only audit script + adversarial pytest suite (5 malformed/nonfinite/forged checks and real model/threshold tests) ran with source models available. It was combined with the earlier original-five-G5 archived evidence, 347 frozen processed-EV/role and brand2 saved-model test suites **with both required original source paths explicitly set**.

```text
.....................................                                    [100%]
37 passed in 5.76s
```

This **37/37 result is the exact standalone local test suite**, not `pytest` of the full connected GitHub PR #36 source tree, not PowerShell execution, not a full original three-archive NC2023 fit, and not G5 `_009` or G6 independent physical-EV acceptance.

The executed code and timestamped reports are packaged in conversation artifact
`HealthCar_BATTERY_BRAND2_ACTUAL_CALIBRATION_AUDIT_20261115.zip`
with ZIP SHA-256
`54afa3865528e9044f7fa125f8d213aab45f4a2f58046e2247a205df61702c6f`.
It includes `audit_normal_calibration.py`, negative tests, JSON and combined pytest transcript. The companion prior
`HealthCar_REAL_EXECUTED_PYTHON_EVIDENCE_20261115.zip` contains the actual brand2 joblib/model receipt, not duplicated in this archive.

## Still OPEN

- Python 3.12 canonical PR #36/Windows pipeline execution, real original brand1 (1.19 GB) and brand3 (55 MB) downloads and model fits.
- Fresh independent physical EV fault-labelled holdout (vehicle-disjoint and frozen 128×8 sensor schema).
- Local original `HealthCar_g5_two_runs_009` byte reattestation (not present in this session), full scientific Battery EV validation, G5/G6 acceptance.
- GitHub Actions runner dispatch, which has repeatedly failed with zero steps (Issue #18).

**Do not upgrade any scientific or deployment PASS flag from this arithmetic/source integrity audit.**
