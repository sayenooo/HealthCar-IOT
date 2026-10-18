# HealthCar data provenance and source access

| Source | Independent physical units | Local contents | Validation status |
|---|---:|---|---|
| BMW i3 field telemetry | 8 trips; vehicle count not established | 563 quantized windows from 55,843 source observations; original trip CSV not bundled | Power regression **leave-one-trip-out**; not vehicle failures |
| NASA Li-ion battery | 4 lab cells | 636 discharge-capacity records (secondary extraction) | **Leave-one-cell-out** SOH forecasting |
| CALCE CS2 | 6 lab cells | 5,662 source-cycle records were analyzed; only final local per-cell/pooled results bundled | External cross-laboratory retrospective evaluation |
| Tesla Model 3, Bolt stationary pack, TUM distribution references | Different source-specific assets | Excluded from this curated release | Prior separate exploratory studies, not merged into a single physical EV |

**BMW provenance:** eight trip windows have two derivation routes: four later trips directly aggregated from original 0.1-s CSV into quantized ten-second means; four earlier trips aggregated from already-quantized five-second means. Thus the retained electrical power is based on mean voltage × mean current, not exact integration of raw instantaneous power. Anomaly flags have no verified fault labels.

**NASA provenance:** Saha & Goebel (2007) NASA PCoE, source [NASA repository](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/). Local `data/processed/nasa_capacity.csv` is from an independently published **secondary extraction**, rounded to six decimals. No original NASA MAT re-extraction verified here.

**CALCE provenance:** Maryland CALCE [research data](https://calce.umd.edu/data). The external experiment used a third-party, preprocessed [CALCE CS2 table](https://github.com/RanitDas21/CALCE_CS2_Battery_SOH_ML/blob/main/CALCE_CS2_cycle_level_dataset.csv), with 6 CS2 cells. Git blob SHA recorded by the parser. Raw CALCE source XLSX not audited. Underlying different discharge rates and chemistries across sources limit domain transfer.

**Evidence fingerprints:** `results/iteration19/FINAL_RESEARCH_AUDIT/evidence_audit.json` includes SHA256 digests for eight frozen outcome tables. Run `python scripts/run_iteration19_release_audit.py` to recompute the saved-output audit; this is distinct from recalculating original source data.

**External file reproduction:** `python scripts/run_iteration17_external_calce.py --download` fetches third-party CALCE CSV over the network on the user's machine, checks the expected Git blob SHA, then recomputes row-level predictions. This release itself contains no raw CALCE row-level CSV.
