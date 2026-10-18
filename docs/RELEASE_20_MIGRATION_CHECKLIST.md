# HealthCar research release candidate (2026-10-19)

**Status: upload pending; draft PR, not a completed code release.** This branch was created to stage a complete, reviewed replacement of the earlier planning-only EV HealthCar repository. The old SCANIA-specific private repository is a separate historical project and must not be altered by this migration.

## Evidence included in the offline release package (not yet present in this branch)

| Research branch | Data | Audited headline | Interpretation |
|---|---|---|---|
| Vehicle monitoring | BMW i3: 8 recorded trips, 563 ten-second derived windows | Power MAE 2.552 kW vs 8.087 kW train-median baseline | Expected contemporaneous power; unusual residuals are **not confirmed faults** |
| SOH forecasting | NASA: 4 laboratory cells | Unseen-cell MAE 0.469 / 1.259 / 1.646 SOH pp, 1/5/10-cycle horizons | Capacity forecasts for laboratory cells, **not road vehicle SOH** |
| External uncertainty | CALCE: 6 different lab cells; third-party extracted cycle data | NASA-fixed empirical coverage 91.1% / 91.9% / 91.8% | Retrospective cross-lab evaluation; intervals do not guarantee future coverage |
| Threshold lead time | NASA: 4 independent 80%-SOH crossing events | Drift flagged 31/40 overlapping positive ten-cycle origins | 40 forecast origins are **not 40 independent battery failures** |

The data domains are unrelated physical assets and must not be merged as if the NASA or CALCE batteries were the BMW i3 pack.

## Required before merging this release PR

- [ ] Stage the complete curated local **Iteration 20 GitHub-ready** package on this branch: source modules, scripts, 5 executed notebooks, derived-data manifests, audited results, tests, paper, presentation, and provenance documents.
- [ ] Preserve source license/redistribution restrictions. Raw BMW source trips, NASA MAT, and original CALCE XLSX are **not** bundled.
- [ ] Confirm no passwords, API keys, sensitive files, notebook credentials, or Python caches are committed.
- [ ] Verify installation: `python -m pip install -r requirements.txt`.
- [ ] Verify the evidence audit: `python scripts/run_iteration19_release_audit.py`.
- [ ] Verify the focused tests: `python -m pytest -q` (91 tests passed **locally** in the offline curated release, not on this incomplete branch).
- [ ] Inspect GitHub Actions status after the full code commit.
- [ ] Confirm the new README explicitly distinguishes *real vehicle monitoring* from *laboratory SOH prediction* and does **not** claim labeled EV failure prediction.

**Do not merge while this note is the only new file.** This branch is an intentionally incomplete handoff pending upload of the local release snapshot.

## Scientific release gate

RESEARCH_ONLY. No confirmed on-road component failure labels; no validated probabilities of EV failures, repair prescriptions, vehicle-specific SOH or field degradation RUL. The report and slides describe research evidence, not a commercially deployed diagnostic system.
