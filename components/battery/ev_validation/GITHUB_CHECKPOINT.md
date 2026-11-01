# Battery EV validation — 29 October checkpoint

Imported on 1 November 2026 from `HealthCar_Battery_Development_2026-10-29.zip`, version 3. Source archive SHA256: `f5563a6f4d306da7023dd14eff4de5f68f74ad5a5f439254ee2e367f68c0b434`.

**ACTIVE_EV_BATTERY_VALIDATION. Full component acceptance: false.**

## Start here

- [Current state](00_CURRENT_STATUS.md) and [machine state](validation_state_after_error_analysis_2026-10-29.json).
- [v7/v8/v9 and DTI audit](START_HERE_2026-10-29.md).
- [19 persistent misses](START_HERE_ERROR_ANALYSIS_2026-10-29.md).
- [Next experiment draft](docs/NEXT_CONDITIONAL_RESPONSE_EXPERIMENT_DRAFT.md), not trained or accepted.
- [DTI clarifications](docs/DTI_REQUIRED_CLARIFICATIONS_2026-10-29.md); the request has not been sent.

Older README/report/state files are dated provenance. All 347 NC2023 EVs are exposed development data. Historical failures and scoped capacity evidence remain intact.

## Verify without downloads

Use isolated Python 3.12 and this directory's pinned dependencies:

```bash
python -m pip install -r requirements.txt
python scripts/verify_oct29.py
python scripts/verify_error_analysis.py
python scripts/check_dti_schema.py
```

The first two commands verify saved predictions, roles, hashes, arithmetic and source examples. The third checks only the retained DTI EV 0 tensors. It does not score DTI or establish a compatible physical input contract.

Reproduce v8/v9 into a new directory:

```bash
python scripts/reproduce_oct29.py ../battery_oct29_reproduction
```

This reuses disclosed development data. For full raw error analysis, follow the error-analysis report; approximately 1.48 GB of primary archives must first be fetched and verified.

## Import boundary

[CHECKPOINT_IMPORT.json](CHECKPOINT_IMPORT.json) lists imported hashes and omitted paths. A 20.1 MB legacy `brand1_snippet_features.npz` intermediate and eight console logs remain in the [original package](https://chatgpt.com/library?file_id=libfile_23e6d7b72aac8191aa82c6e52b592483&account_id=personal). Structured results, scripts, protocols, vehicle features, the historical failure model and audit figures/examples are retained. Restore the omitted intermediate for legacy v4/full early-history reproduction.

Original `manifest.json` and `EVIDENCE*.json` describe the full source package and intentionally retain omitted-file entries. They were not rewritten as current-checkout manifests. `CHECKPOINT_IMPORT.json` defines this import; new repository documentation is outside its inventory.

Publication adds no new training or independent test. The separate INL capacity result is documented in [the capacity report](../evidence/research_report_ru.md).
