# G6 Battery external EV data passport — unfilled template

> **NOT A COMPLETED AUDIT.** Use only after authorized access to real primary data. Store source files, personal identifiers, raw VINs and agreement records outside Git; publish only non-identifying metadata and digests where allowed.

## Acquisition / license

- Publisher: IVST / State Key Laboratory of Intelligent Vehicle Safety Technology
- Dataset/version URL: https://ivstskl.changan.com.cn/?p=2697
- License/terms URL: https://ivstskl.changan.com.cn/?p=2758
- Access permission granted: **UNVERIFIED**
- Applicable noncommercial / redistribution constraints reviewed: **UNVERIFIED**
- Source sample selection and archive SHA-256: **NOT YET MEASURED**
- Researcher's local private evidence location: **DO NOT COMMIT**

## Physical cohort

- Number of physically independent EVs: **UNVERIFIED**
- Distinct packs / pack replacements: **UNVERIFIED**
- Group identity provenance (hashed locally, securely): **UNVERIFIED**
- Overlap with existing NC2023/BMW/INL/training EVs: **UNVERIFIED**
- Vehicle-level and temporal split defined before evaluation: **NO**

## Signals and clocks

| Field | Claimed unit | Verified real CSV unit? | Missingness | Clock handling |
|---|---|---|---|---|
| `terminaltime` | not assumed | NO | unknown | source timezone/cadence unknown |
| `soc` | publisher says SoC | NO | unknown | no retrospective interpolation until audited |
| `totalvoltage` | not assumed | NO | unknown | no normalization until verified |
| `totalcurrent` | not assumed | NO | unknown | sign convention unknown |
| `batteryvoltage` | encoded cell list unknown | NO | unknown | cell ordering / count unknown |
| `probetemperatures` | encoded probe list unknown | NO | unknown | probe ordering / count unknown |

Other candidate fields are listed in `docs/CHANGAN_FIELD_AUDIT.md`. Scan locally with `scripts/audit_changan_field_csv.py`.

## Target and external test

- Battery A dated fault/service labels: **NOT ESTABLISHED**
- Battery A comparable negatives: **NOT ESTABLISHED**
- Battery A admissible recall/FPR claims: **NONE**
- Battery B independent reference capacity/SOH origin: **NOT ESTABLISHED**
- OCV-SoC calibration/right to use: **NOT ESTABLISHED**
- Battery B target horizon and units: **NOT FROZEN**
- Training, validation, independent external vehicle split: **NOT FROZEN**
- Baseline persistence/trend and metrics: **NOT FROZEN**
- Leakage checks (future timestamps, full-cycle features, fitted scalers): **NOT PERFORMED**

## Decision log

- **STATUS: BLOCKED_PENDING_AUTHORIZED_PRIMARY_DATA**
- No current model accuracy, failure-risk probability or EV-level diagnosis follows from this template.
- Metadata-only schema QC is a prerequisite, not a validation result.
