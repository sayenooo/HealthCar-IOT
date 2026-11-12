# G6 real-source strict temperature-support test — no comparable strata

**Executed:** 13 November 2026 on original TUM Bilfinger 2025 public release.  
**Actual outcome:** `NOT_COMPARABLE_UNDER_NARROW_TEMPERATURE`. **No corrected two-car fault signature is estimable from these recordings.**

## Integrity and protocol provenance

- [Original TUM data release](https://mediatum.ub.tum.de/1765567); [Bilfinger et al. 2025 study](https://doi.org/10.1038/s44406-025-00010-8).
- The [narrow-support protocol](../../plans/G6_TUM_ID3_NARROW_TEMP_SUPPORT_20261113.md) was committed in `fd10c83e71db0fdcd365cd330c871f75d00f4d6d` **before** the strict test executed. The earlier SoC and broad-temperature results were already known; the current work is explicitly a post-discovery sensitivity study rather than a blinded confirmatory test.
- Original public archive downloaded in an isolated GitHub Actions environment; **29/29 original file SHA-512 checked** against the author's own `checksums.sha512`. No source ZIP or raw Feather committed.
- Paper-described faulty-cell VW ID.3 raw Feather SHA-256 `44ea537f46defb9fd6cd8cbe6cbc84a82b69ee3f99a559e337034cfddc1654d3`.
- Reference-recording VW ID.3 raw Feather SHA-256 `02a4429eae6626a23dd1c49332b17d268448bc20b0bc1d0837f0bf0a1664288f`.
- Code: `scripts/compare_bilfinger_id3_narrow_temperature.py`. All **200** fixed 10-SoC × 0.5°C temperature cells were considered; strict common-support eligibility was applied **within** those cells, with no imputations or threshold optimization.

## The critical actual result: lack of joint SoC–temperature overlap

The **empirically common** measured median-of-19-pack-probe temperature support was **23.1–23.4°C**. Inside this exact common range:

| Source | Original measurement rows | Rows within exact common temp support | Unique 300s clock blocks with eligible rows |
|---|---:|---:|---:|
| Paper-labelled defective VW ID.3 | 69,408 | **19,931** | **139** |
| Published VW ID.3 comparison (not adjudicated healthy) | 45,331 | **7,703** | **90** |

**But these eligible rows occupy nonoverlapping SoC bands.** The full SoC availability table, for all source rows in the exact common temperature range:

| BMS SoC band | Fault-labelled vehicle rows | Comparison vehicle rows |
|---|---:|---:|
| 0–10% | 0 | 3 |
| 10–20% | 0 | 4,519 |
| 20–30% | 0 | 3,181 |
| 30–40% | 0 | 0 |
| 40–50% | 0 | 0 |
| 50–60% | 6,788 | 0 |
| 60–70% | 7,713 | 0 |
| 70–80% | 5,430 | 0 |
| 80–90% | 0 | 0 |
| 90–100% | 0 | 0 |

Observed median temperature *within the common-support-eligible set* was 23.2°C for **both** vehicles, but **not at the same SoC**. Therefore matching their overall temperature medians would falsely imply experimental comparability.

- **0 / 200** fixed SoC × 0.5°C cells have at least 30 original measured rows from each vehicle.
- **0 / 200** cells have at least 5 source 300-second blocks from each vehicle after deterministic first-eligible-row thinning.
- Therefore **NO** fault-minus-reference voltage-spread difference is estimable under the strict temperature rule. The script output preserves nulls rather than returning the earlier +24 mV effect as a temperature-adjusted number.

## Correct scientific interpretation

Previous results were real **unadjusted** measurements: global 13 vs 10 mV median voltage spread, and 36 vs 12 mV at 10–20% SoC under broad 20–25°C conditioning. But a broad temperature window concealed **nonoverlapping actual temperatures conditional on SoC**. Once restricted to empirically common temperature support, the faulty-car recording occurs at 50–80% SoC while the comparison recording occurs at 0–30% SoC. This is a **positivity / common-support failure**.

Consequently, our earlier observation **cannot** be described as a temperature-controlled fault discriminator. The strict result does not prove the original signal was false, or that temperature alone caused it — it shows **these two recordings cannot resolve the question**.

No onset/service time, independently certified healthy negative, held-out fleet, model scoring, SOH reference, prospective alert, recall/FPR or causal fault attribution is established. **Battery G6 acceptance remains false.**

## Next defensible step

Obtain a **third physically distinct EV recording** (or a set of repeated independent vehicles) with actual overlap in BMS SoC **and** measured pack temperature under comparable charging conditions, source permission, and verified fault/adjudication status. Preregister the comparison before any new labeled outcome evaluation; do not tune thresholds by the two known observations. If such an EV cannot be found, keep this as a documented **source limitation** rather than publishing a temperature-adjusted effect.

No original HealthCar models, source telemetry, thresholds, or scientific acceptance flags were modified.
