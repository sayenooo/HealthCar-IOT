# G6 — independent physical-EV cohort eligibility preflight

**Prepared:** 13 November 2026. **Scope:** claim-sheet quality control, not training, scoring or scientific acceptance.

## Why this gate exists

The HealthCar Battery A model has previously used all 347 NC2023 EVs as disclosed development evidence. Another filename, brand, public dataset or set of recording fragments cannot automatically be described as a new independent test.

- The original [Cao et al. public Zenodo record](https://zenodo.org/records/10656500) describes DTI, QAS, GIS source groups. HealthCar already inspected **DTI vehicle 0** on 29 October in `components/battery/ev_validation/docs/DTI_REQUIRED_CLARIFICATIONS_2026-10-29.md`. We must not call the whole DTI source wholly unseen just because a new evaluation codepath is written. Specific unused vehicle subsets would require separate, predeclared exclusions and cross-release identity checks.
- The [Public Battery Field Data curator's EVBattery audit](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/evbattery_SCHEMA.md) reports **49 EVBattery `battery_dataset3` vehicles matching the NC2023 brand2 source**. That finding is from an external curator, not a new HealthCar raw-VIN reidentification. Whole-EVBattery and dataset3 independence claims are therefore blocked.
- The [Changan public author sample](https://github.com/HoraceLiu1010/Multi-modal-SOH-estimation-framework) contains **one EV**; it cannot demonstrate multi-vehicle independent generalization.
- The [Xie et al. open pilot](https://zenodo.org/records/18328701) contains swappable LFP packs, not a confirmed passenger-EV battery fleet. Its 271-device metadata audit is research QA, not external passenger-EV diagnosis.
- The [Cao Nature Communications article](https://doi.org/10.1038/s41467-025-56832-8) describes four physical fault mechanisms; the published tensors and binary per-vehicle labels still need their original time, sensor and event definitions before use in a prospective external evaluation. The external [curator's Cao schema audit](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/cao_SCHEMA.md) describes measured/model-derived channel mixing and absent source timestamps as release-specific limitations.

None of these statements creates an independent EV performance result.

## What the tool checks

`scripts/preflight_external_ev_cohort.py` consumes a *manually authored JSON claim sheet* and reports:

- Source access and license-use status.
- Evidence for independently identified physical **EVs** and **battery packs**, and proof of non-overlap with development.
- Source clock, measurement units and separation of measured inputs from previously model-generated outputs.
- **Battery A**: independently adjudicated and dated physical fault/service outcomes, normal controls, and a horizon frozen before the holdout.
- **Battery B**: independently measured reference capacity/SOH, a known measurement method and a frozen prediction horizon.
- Special known source conflicts: Cao DTI, EVBattery dataset3, the Changan one-EV sample.

The CLI is **fail-closed** on missing/unknown fields, extra schema fields, mismatched public source/partition combinations and malformed states. It doesn't open source telemetry or check whether human assertions are true.

## Run (no new dataset required)

From the repository root:

```bash
python scripts/preflight_external_ev_cohort.py \
  --claims examples/g6/cao_dti_metadata_claims.json \
  --output /path/to/NEW_external_cohort_preflight.json

python -m pytest -q tests/test_external_ev_preflight.py
```

The checked-in example is deliberately **BLOCKED**. The output reports which criteria are missing; e.g. `KNOWN_SOURCE_EXPOSURE_DTI`, `FAULT_EVENT_TIME_UNVERIFIED`, `MEASUREMENT_CONTRACT_UNVERIFIED`, `DEV_OVERLAP_NOT_EXCLUDED`.

Use the example as a *schema template*, not as a representation of newly verified field facts. Edit a **local copy** and keep actual VINs/pack IDs, raw evidence, private provider emails and license agreements **outside the repo and outside this tool's input JSON**. The input schema **rejects private asset identifiers entirely**, including VINs and pack IDs. The output includes only fixed public source IDs and allowed partitions. Physical-source independence must be verified through separate private evidence and external review, not an identifier submitted to this tool.

## Result meanings

| Status | Meaning | What it does NOT mean |
|---|---|---|
| `BLOCKED` | At least one claim-sheet evidence condition is missing, or a known source-exposure exception applies | Source is unsuitable for every other kind of research; only the requested *independent passenger-EV claim* is blocked |
| `REQUIRES_INDEPENDENT_REVIEW` | Every manually claimed requirement is marked complete and no encoded exception fires | **Not** independently verified: false or mistaken declarations are still possible; **not** permission to score a hidden holdout |
| `independent_ev_acceptance=false` | Always — this utility cannot change scientific project acceptance | Never an external Battery A/B PASS |

Even an all-green claim sheet must be independently supported by source records, reviewed by another researcher and frozen to a versioned protocol *before opening held-out outcomes*. The script never trains or scores a model and never asserts validated fault probabilities or target prediction error.

## Why the separation matters

The current G5 offline replay verified code and frozen research computations across separate lab/field sources. It was not an end-to-end single EV system. The G6 gate asks a separate question: whether a method can generalize to genuinely unseen, independently evidenced **physical passenger EVs**.

For further steps see [G6 original candidate tracking](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/6), [Cao metadata-only audit](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/9) and [Changan data-access and preregistration draft](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/7).

**Status: no new eligible independent EV test established; G6 scientific acceptance remains open.**
