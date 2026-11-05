# Current battery work — 5 November 2026

v11 feature augmentation has been executed: six candidates, 347 disclosed EVs, 719 checks passed.

Primary inner-selected recall/FPR: brand1 70.00%/7.74%, brand2 56.25%/6.06%, brand3 66.67%/7.69%. Only brand1 meets all primary development gates. The separately predeclared combined-feature comparison meets numeric gates for brand1 and brand3, but fails brand2; it is not substituted posthoc for the primary policy.

Full Battery EV Validation remains ACTIVE. No fresh independent cohort or DTI scoring. Scoped INL capacity evidence remains unchanged.

Latest report: [v11](reports/experiments/20261105_feature_augmentation_v11/REPORT.md).
Latest run state: [summary](reports/experiments/20261105_feature_augmentation_v11/summary.json).

The [v11 error and selection audit](reports/experiments/20261105_v11_error_audit/REPORT.md) is now complete. Five brand2 anomalies are missed by all six candidates; even their descriptive union reaches only 11/16 (68.75%), below the required 12/16. Brand3 misses are detected by other candidates, but their union violates FPR. All 60 inner policy choices were reproduced; calibration influence is documented without changing thresholds.


The [brand2 full-history comparison](reports/experiments/20261105_brand2_full_history/REPORT.md) is complete. The fixed ExtraTrees model detected 11/16 anomalies with the cleaned reservoir and 9/16 with all clean fragments, at 2/33 false alerts in both arms. All five shared misses persisted. Close this sampling experiment and prioritize dated fault/service evidence with aligned telemetry and comparable controls. Full battery acceptance remains open.

The [dated incident source review](reports/source_search_20261105/README.md) verified the Shenzhen workbook and two fleet CSV files. A small time-aligned incident/control example from an in-service fleet is the next acquisition step. An English inquiry is prepared for the authors. No new cohort was scored.
