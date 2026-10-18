# Evidence boundaries, decisions and scientific caveats

1. **No confirmed EV failures.** BMW power residual alerts are novelty/review events, not fault classifications. There is no valid precision, specificity or failure-risk calibration for actual faults.
2. **Disconnected physical assets.** The BMW road vehicle does not share identity or measurements with NASA or CALCE laboratory cells. Never attach an individual lab SOH forecast to a road car.
3. **Independent counts are small.** Eight BMW trips do not mean eight distinct EVs. NASA first-passage analyses have four crossing events. Hundreds of overlapping forecast origins are correlated, not independent failures.
4. **No full primary-source reconstruction.** Original BMW 0.1-s source files, NASA MAT and CALCE XLSX were not re-extracted in this curated release. The reproducibility audit checks frozen derived predictions/aggregates.
5. **Temporal and domain shift.** Work uses trip-level and cell-level holdouts, but these do not guarantee prospective performance under unseen EV models, ambient conditions, battery chemistries, or fault modes.
6. **SOH conditions.** The research forecast assumes current laboratory capacity is measured when predicting future lab cycle capacity. A commercial BMS cannot infer these labels without additional estimation and calibration.
7. **Uncertainty is empirical.** 90%-nominal intervals are not guaranteed on dependent time series. Wider intervals can improve coverage while being less practically useful.
8. **80% SOH is an illustrative study threshold**, not a manufacturer-certified replacement rule.

**Publication gate:** retain `RESEARCH_ONLY` for both branches. Block vehicle-specific SOH, failure probabilities, component replacement and safety actions until matched longitudinal EV data and labeled outcomes are collected.
