# Repository cleanup and research checkpoint — 1 November 2026

Starting GitHub commit: `51dfb251fee2c8daaaaac87c91a026116c81ce1a`.

## Removed duplication and obsolete instructions

- Removed seven byte-identical files from `components/battery/src/healthcar/`: the empty initializer and six laboratory modules (`cross_cell_soh`, `external_calce`, `forecasting`, `online_soh_adaptation`, `soh_threshold_events`, `soh_uncertainty`). The initial battery entry point now imports their existing root `src/healthcar/` implementations. Full-repository checkout is required.
- Removed `docs/RELEASE_20_MIGRATION_CHECKLIST.md`, whose upload-pending instructions had already been superseded by repository publication.
- Moved six historical release artifacts unchanged into [docs/archive/release20](archive/release20/README.md): the release manifest, defense notes, presentation PDF/PPTX, final report PDF and steps 133–140 note. The manifest still describes its original release paths, not the current checkout.
- Retained original plans, datasets, research results, source attribution and negative experiments. Motor code and compressed evidence are unchanged.

## Recorded completed work

- Imported 217 files from the 29 October Battery Development package, including code, protocols, vehicle features, saved predictions, failed external transfer, error-analysis examples and DTI schema evidence. [CHECKPOINT_IMPORT.json](../components/battery/ev_validation/CHECKPOINT_IMPORT.json) records their SHA256 identities and source archive identity.
- Omitted one 20.1 MB legacy v4 intermediate and eight console logs from the Git selection. They remain recoverable from the original package; structured evidence and original manifests are retained. See the [reproduction boundary](../components/battery/ev_validation/GITHUB_CHECKPOINT.md).
- Added dated report snapshots for Inverter, Thermal, Charging and separate INL capacity evidence, with source links. The first three full code/data implementations are linked separately and are not yet imported as runnable folders.
- Updated the root/component READMEs, [milestone matrix](COMPONENT_MILESTONES.md), ten-task [capability registry](../plans/capability_registry.csv) and [next research gates](../plans/NEXT_RESEARCH_GATES.md).
- Added a separate Python 3.12 CI job for the current battery checkpoint. Extended binary attributes to protect compressed arrays, models and binary source-audit evidence.

## Verification performed

| Check | Result |
|---|---|
| Historical release audit | Passed; eight frozen evidence files checked |
| Root Python tests | 91 passed on Python 3.12 |
| Initial battery entry point | Imports the shared root modules successfully |
| Saved v8/v9 verification | 18 checks passed |
| Error-analysis verification | 17 checks passed |
| Retained DTI tensor schema | 14 checks passed; no DTI model scores |
| Imported content identities | All 217 SHA256 hashes match the source selection |
| Archived artifacts and removed duplicate modules | Verified byte-for-byte against the previous checkout |
| Python/JSON parsing and registry | Passed; ten unique A/B tasks with existing evidence paths |

These are evidence and packaging checks. No new training, fresh external validation or full regeneration of the older component packages was performed during cleanup. CI execution after publication is reported separately from local verification.

## Continuing instruction

Keep Battery EV Validation **ACTIVE**. Freeze and execute the conditional voltage/temperature-response experiment defined in the [next gates](../plans/NEXT_RESEARCH_GATES.md), retain original acceptance thresholds and seek a fresh compatible physical-EV cohort before claiming external acceptance. Preserve the separate **PASS_SCOPED** capacity result. Final system integration remains open.
