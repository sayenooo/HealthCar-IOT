# G6 TUM ID.3 temperature / time sensitivity protocol — pre-run

**Prepared before first temperature-conditioned paired-source run:** 13 November 2026.  
**Scope:** descriptive source-measurement robustness; **NOT** HealthCar model acceptance, prospective prediction, or fault causality.

## Immutable source / existing evidence

Source: public [mediaTUM Bilfinger 2025 release 1765567](https://mediatum.ub.tum.de/1765567), verified against its original publisher `checksums.sha512` **29/29 member checks**. Use **exactly** the paper-labelled defective-cell ID.3 `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather` and preselected comparison recording `VW_ID3_JB_8A_CEE7_FTM_2024.feather`. See [original two-car protocol](G6_BILFINGER_ID3_PAIR_PROTOCOL_20261113.md) and [original results](../reports/tum_bilfinger2025_id3_pair_20261113/README.md). The comparison recording has **not** been independently certified healthy.

The prior comparison found a larger raw cell-voltage max-minus-min spread at 0–20% BMS SoC in the paper-labelled fault case. This follow-up is explicitly an **exploratory robustness check prompted by that result**, not a new blinded independent experiment. We will retain *all* bins, including null and reversed differences.

## Predeclared inputs

For both cars:
- Measured `SOC` (%), `I` (A), `U` (V), source elapsed `time_s` (seconds) and **108 `cell_voltage_N` series-position channels** (V).
- Temperature columns named **`pack_temp_N`**, all finite values in a row; require **at least one** matching indexed pack-temperature column and the *same index set* for both cars. If the names differ or no valid temperatures exist, mark the entire temperature comparison **BLOCKED / not comparable**, never silently use an unlabeled alternate `T`, `ambient_air_temp` or temperature proxy.
- Per-row pack temperature = the **median** across the declared `pack_temp_N` channels (°C). This is not a core cell temperature and does not remove spatial temperature heterogeneity.
- Continue using only measured cells for voltage spread `1000 × (max(cell voltage) − min(cell voltage))` in mV. Do not use author-derived `Q`/SOH or model outputs.

## Fixed stratification and sampling rules

1. Primary SoC bins: **[0,10), [10,20), …, [90,100] %** BMS SoC, last includes 100%.
2. Temperature bins: **5°C fixed bands from −20°C through +80°C**, half-open, with 80°C included in final bin. An out-of-band observed row is excluded from *temperature-binned* comparison but counted.
3. Joint bins: every **SoC × temperature** combination. Minimum **30 valid measured rows per vehicle per joint bin**. Return **null** rather than substitute another band if underpowered. Report the *entire* grid without choosing a favorable band.
4. A separate 5-minute deterministic downsampling sensitivity: split original elapsed `time_s` into fixed, origin-relative [0,300), [300,600)… seconds, keep the **first valid source row** per 300-second block. Require source times nondecreasing, finite and nonnegative; fail closed on clock reversal rather than sort/interpolate. Then summarize spread per SoC bin with **at least 5 time blocks per vehicle**. These time blocks are correlated and **not independent cars**.
5. Report full-source row counts, discarded rows and ranges of temperatures, SoC and elapsed time, without exporting raw row measurements or timestamps.

Do not derive confidence intervals or p-values under the incorrect assumption that raw rows or 5-minute blocks are independent vehicles. If there is no joint SoC/temperature overlap, the answer is **not comparable** rather than positive/negative signal.

## Scope and required caveats

Temperature is only partially controlled by this coarse binning. Other variables include pack age, battery history, ambient conditions, manufacturer calibration, protocol and charging stress. Observed voltage-spread differences cannot be uniquely attributed to a fault. The published positive case has **no independently verified onset timestamp** and the chosen reference is **not independently adjudicated negative**.

**No model fit or scoring**, no fault recall/FPR, no prospective RUL, no truly independent Battery A validation, and no independently measured Battery B SOH target. The script must always return `battery_g6_accepted=false`.

This protocol is authored **before opening new temperature-conditioned outcomes**. The preceding original SoC result is already known, so this is a transparent **post-discovery sensitivity analysis** (not a confirmatory preregistration).
