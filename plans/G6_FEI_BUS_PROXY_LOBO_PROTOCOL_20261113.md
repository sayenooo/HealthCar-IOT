# G6 Battery B — independent-vehicle, proxy-label field benchmark (preregistered)

**13 November 2026. Source:** Zicheng Fei, *Real EV dataset* v3, Mendeley Data [10.17632/j9ky68gnd3.3](https://data.mendeley.com/datasets/j9ky68gnd3/3). Four **commercial electric buses**, not passenger EVs. This study is an **engineering proxy benchmark**, NOT an independent measured-capacity SOH or a fault-detection validation.

## Source evidence and limitations

The original publisher description says only that it contains battery data from commercial EV buses; no methods, variable definitions, longitudinal dates or ground-truth tests. An [independent source schema audit](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/fei_bus_SCHEMA.md) reports four CSV files `vin1.csv`, `vin5.csv`, `vin12.csv`, `vin19.csv`; table columns `SOH`, `SOH(OCV)`, `mileage`. `SOH` and `SOH(OCV)` are **unverified, potentially algorithm-derived proxies**. Some values exceed 1; `mileage` unit appears km but publisher did not document it. Table order has backward mileage jumps and **no timestamps**. No data-cleaning assumption may silently turn these into a chronological degradation sequence.

The direct Mendeley **public API** must supply each original CSV's URL, size and SHA-256. These hashes must be re-computed over the actual downloaded bytes. Do not upload CSV files or individual vehicle traces to HealthCar.

## Fixed baseline study (before opening any new Fei original data here)

1. **Target**: original publisher column `SOH` as a *proxy only*; numeric, finite values as released (including >1). Do not treat it as an independently measured capacity ratio or true state of health.
2. **Feature**: `mileage` alone. Do **not** use `SOH(OCV)` because its unknown derivation may expose target information and its values exceed physical capacity ratios.
3. **Four outer folds**: hold out **all rows** from one original file/vehicle. Train only on the **three other bus files**. Absolutely no row-wise random split.
4. **Model A (reference)**: one training **equal-bus-weighted mean** proxy SOH, without fitting the held-out bus.
5. **Model B (fixed ridge regression)**: standardized training mileage with weighted intercept and one linear slope, each training bus assigned total weight 1/3. Fit `slope = covariance(x_std, y)/(variance(x_std)+1.0)` with **fixed ridge penalty 1.0**; training mean and SD computed from only training buses. Do not select penalty or clip output based on held-out bus.
6. Report **per-heldout-bus MAE** of baseline versus fixed model and **unweighted mean of four heldout-bus MAEs**. No confidence intervals treating within-bus rows as independent. Keep all folds, including worsened scores and outliers. Never select a single favorable bus as the result.
7. Report shape, finite row counts, proxy label ranges, mileage-range overlap and counts of backwards mileage jumps in published row order as descriptive caveats. **Do not infer a causal aging rate, chronological future forecast, true capacity, fault onset, or validated EV predictive maintenance**.
8. Result always has `external_battery_b_reference_capacity_verified=false`, `independent_passenger_ev_test=false`, `model_target_is_proxy=true`, `battery_g6_accepted=false`.

This task tests **whether even a naive mileage-based proxy regression can transfer between four real buses**. It does *not* establish what either SOH index truly measures.

## Separate stronger source candidate — RWTH Aachen

[RWTH nine-car source DOI 10.18154/RWTH-2024-01907](https://publications.rwth-aachen.de/record/979878) reports **nine field-operated EVs** with separate chassis dynamometer battery-capacity tests [Rücker et al. 2024](https://doi.org/10.1016/j.est.2024.111030). The repository lists an original 82.0 MB ZIP, potentially more appropriate as Battery B measurement reference than Fei.

**However:** the publisher's public download endpoint currently responds to automated GitHub Actions requests with a 248-byte `fast-challenge` HTML page instead of a ZIP. No archive was obtained, no contents or capacity labels inspected, and **no attempt to bypass the website's access challenge** is planned. The script `scripts/inventory_rwth_2024_ev_archive.py` works only if an authorized researcher manually downloads the original ZIP. Do not falsely mark this data as acquired or validated.

## Scientific decision

Proxy feasibility can be demonstrated if the original Mendeley CSVs and publisher checksums are verified. **G6 Battery B scientific acceptance remains blocked** until separately measured reference capacity/SOH, physical independence, eligible passenger-EV data and an appropriately frozen evaluation are established. Likewise, Battery A fault detection remains unvalidated independently.
