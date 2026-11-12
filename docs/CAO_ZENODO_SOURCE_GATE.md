# G6 — Cao et al. public EV fault dataset: metadata gate

**Status: metadata source candidate only; NO independent external Battery A acceptance.**  
**Prepared:** 13 November 2026.

## Primary source and verified claims

- Official open Zenodo record: https://zenodo.org/records/10656500 (v1; DOI `10.5281/zenodo.10656500`).
- Paper: https://doi.org/10.1038/s41467-025-56832-8, *Model-constrained deep learning for online fault diagnosis in Li-ion batteries over stochastic conditions*, Nature Communications (2025).
- Official record/paper claim: **18.2 million entries from 515 vehicles** of three anonymized manufacturers **DTI, GIS, QAS**, with four described mechanisms: thermal runaway (TR), electrolyte leakage (EL), internal short circuit (ISC) and excessive aging (EA).
- The paper says labels for failure cases were assigned *retrospectively* by engineers after disassembling and characterizing failed packs. This is not proof that public files contain dated onset/service records.
- Official data record contains seven ZIP files, about **38.1 GB total**, with publisher MD5:
  - DTI.zip: `400135e26d8bac65cc171e63f71fd5dd`
  - GIS.zip: `2b4d5f9d0d045bbe5bb0318ea84f7e7e`
  - QAS_1.zip: `a3d3a182c7c82df26073a53f698148c8`
  - QAS_2.zip: `9183ff01f6cf3e187716ca3a2d7f6b53`
  - QAS_3.zip: `7cb6410cac2c44890eaccd9d594887bf`
  - QAS_4.zip: `d138ef98e2fb77c12afc88a6043e3be8`
  - QAS_5.zip: `f420b38bab7aca514ab834cbfa0010b8`

The official Zenodo licence identifier must be captured verbatim from the API and its conditions reviewed separately. **Do not assume that inspecting a published MD5 equals downloading or verifying archive bytes.**

## Existing HealthCar evidence means DTI is *not* unseen

The current project has already inspected the **DTI vehicle 0** tensors from precisely this Zenodo record:
`components/battery/ev_validation/docs/DTI_REQUIRED_CLARIFICATIONS_2026-10-29.md`.

- Three arrays include shapes `(74,1,7)`, `(74,175)`, `(74,176)`; the inferred 85-cell layout is *not* a manufacturer-verified schema.
- Stored voltage scales and SOC conventions are unresolved; the released export/normalization and fit-fitted scalers are unavailable.
- `Labels.xls` includes **80 DTI vehicles, only 3 labeled anomalies**. No physical overlap adjudication with NC2023, raw clock reconstruction or prospective incident times was completed.
- No DTI model scores were computed and no new external test was opened.

**A previously read source is development/exploration evidence, never automatically a new independent holdout.**

## Secondary independent curator — flag, do not turn into HealthCar measurements

The outside catalogue [Public Battery Field Data](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/cao_SCHEMA.md) reports after reading all released archives:

- **514** released vehicle folders: 80 DTI, 393 QAS, 41 GIS, against 515 stated in the paper.
- Public per-vehicle `Labels.xls` is **binary**, not the paper's four-way per-event classifications; DTI 77/3, QAS 335/58, GIS 41 with no label table.
- Released tensor files have **no usable calendar timestamps**, and no documented per-vehicle source-to-trained-model mapping or preprocessing exporter.
- The curators infer a different voltage scale for DTI/QAS, missing-current placeholder stretches in QAS and model-output columns mixed into tensor input arrays. These are **third-party analytical findings**, not independently verified by HealthCar.
- Their loader `cao_SCHEMA.md` explicitly distinguishes measured and model-output channels; a transfer procedure that treats model outputs as fresh physical sensors would be invalid.

Until reproduced/clarified, these discrepancies are blockers rather than evidence of data corruption or a model's success.

## Reproducible source-only check (does NOT download the 38 GB)

Retrieve the *public metadata record* via Zenodo's REST API (about tens of KB), then audit offline:

```bash
curl -fL --retry 2 https://zenodo.org/api/records/10656500 \
  -o /path/to/cao_record.json

python scripts/audit_cao_zenodo_record.py \
  --record-json /path/to/cao_record.json \
  --output /path/to/new_cao_metadata_gate.json

python -m pytest -q tests/test_cao_zenodo_record.py
```

The script verifies DOI, record ID, presence of all seven named archives, per-file sizes and published MD5 strings. It records the source JSON's SHA-256 and licence identifier, but **does not download or hash archive bytes**. Even on PASS its output status is always `METADATA_MATCHED_ARCHIVES_NOT_DOWNLOADED`, and `battery_a_g6_accepted=false`.

No raw 38 GB data, trained models or private VINs should be committed.

## Next scientific action, source-aware and predeclared

1. Obtain a proper **raw source dictionary** for current, voltage, temperature, SOC, scales, list ordering, time interpretation and preprocessing for DTI/QAS/GIS. Preserve original source domain.
2. Confirm **unique physical EVs and pack identity** across releases (especially NC2023 vs Cao DTI/QAS/GIS). When identity is unverifiable, report **independence unknown**, not unseen EV.
3. Seek **dated, independently confirmed onset/service events** and normal controls, with information availability timestamps. A vehicle-wide binary historical label is insufficient for prospective failure forecasting.
4. Define and freeze adaptation/normalization on development data alone, including correct voltage units, missing source values and any original model-generated columns. Reject model-output leakage.
5. After lawful access to *unseen* eligible EVs, freeze the independent external evaluation as specified in `plans/BATTERY_G6_EXTERNAL_VALIDATION_PROTOCOL_DRAFT.md` in **PR #7**. Report one score per physical EV where appropriate, with ROC-AUC/recall/FPR/AP and sample uncertainty. Failure to meet the original recall gate is not a PASS.

**Decision: BLOCKED for independent passenger-EV model acceptance.** This is a provenance check and metadata candidate screening, not a new HealthCar detection result.
