# G6 / TUM ID.3: narrow common-temperature-support sensitivity (exploratory)

**Protocol prepared:** 13 November 2026, **before inspecting the narrow-temperature follow-up results**.

This is an **explicitly post-discovery robustness analysis**, because earlier two-car results (SoC-only, then broad 5°C-temperature bins) are already known. It must NOT be presented as a blind validation, new independent EV cohort, inference of defect causality, or HealthCar model performance.

## Fixed source and comparisons

- Original TUM mediaTUM [Bilfinger 2025 public ZIP](https://mediatum.ub.tum.de/1765567), verified against the original publisher's internal **29 SHA-512 checksums**.
- `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather` = paper-described defective-cell vehicle.
- `VW_ID3_JB_8A_CEE7_FTM_2024.feather` = previously chosen reference recording, **not certified healthy**.
- Both files must have exactly corresponding 108 `cell_voltage_N` measured channels, matching `pack_temp_N` sensor positions, `SOC` (%) and `time_s` (seconds). No `Q`/SOH/model output. Reject schema mismatch without substituting files.

## Stricter common temperature support

The **observed previous source ranges** were 21.4–23.4°C and 23.1–25.5°C (median of 19 pack probes), so their *possible* common support is about **23.1–23.4°C**. We will calculate the exact closed interval as `[max(min(T_fault), min(T_reference)), min(max(T_fault), max(T_reference))]` using all rows meeting the previously defined finite-sensor/SoC/current quality rule. This is an **eligibility filter**, not an estimated failure threshold.

Then compute the complete, fixed grid of BMS SoC (0–10, 10–20, …, 90–100%) × pack-probe-temperature **0.5°C bins from 20°C to 30°C**, with temperature interval boundaries half-open (the final 29.5–30 bin includes 30). **Inside each grid cell, exclude rows outside the exact common-support interval**, even if the 0.5°C bin itself overlaps common support.

- Require **at least 30 measured rows per vehicle** in the same SoC × 0.5°C bin. If either side lacks 30, output **null/NOT COMPARABLE**, not an extrapolation.
- Primary descriptives: sample size, median and p95 of `1000 × (max(cell V) − min(cell V))` for *each* vehicle, and fault-minus-reference difference of medians in mV. Report **all grid bins** and the number that qualify, including 0 and negative contrasts.
- Also report how many rows each source retains under exact common-support eligibility, regardless of SoC, plus each source's actual median temperature in retained rows.
- A 0.5°C bin and even identical nominal 23.2°C median temperature **do not control age, SOC calibration, pack history or sensor error**.

## Time-dependence sensitivity

- Split each car's original elapsed-time axis into fixed **300-second blocks** with `floor(time_s / 300)`, starting at source time zero.
- Within **exact common-support-eligible** rows, retain the **first** row in each block (no sorting, no label-based or spread-based choice).
- Recompute SoC × 0.5°C comparisons using these retained rows, requiring **at least five time blocks from EACH vehicle** per joint bin. Return null for inadequate bins.
- Counts of time blocks are *not* independent EVs; do not compute confidence intervals, p-values, recall, false positive rates or performance accuracy from them.

## Mandatory stop rules

- No overlap in exact measured pack temperature => status **NO_COMMON_TEMPERATURE_SUPPORT**, all differences null.
- No qualifying SoC × 0.5°C bins => status **NOT_COMPARABLE_UNDER_NARROW_TEMPERATURE**, with all measured coverage and missing-bin counts retained.
- If source clock reverses or sensor arrays mismatch, fail closed; do not interpolate or repair from future information.
- If comparisons exist, status **EXPLORATORY_NARROW_TEMPERATURE_COMPARISON_ONLY**, not a validated physical fault discriminator.
- `model_scored=false`, `independent_physical_ev_cohort=false`, `battery_g6_accepted=false` under **every** outcome.

The previous full two-ID.3 analysis used broader bins and time thinning and was not confirmatory. This new test specifically seeks to **falsify or delimit**, rather than reinforce at any cost, the apparent low-SoC voltage-spread difference.
