# G6 TUM Bilfinger 2025 — executed real faulty-ID.3 Feather source QA

**Executed:** 13 November 2026 on the public mediaTUM 1765567 release.  
**Scientific decision:** **SOURCE_SCHEMA_QC_PASS; independent Battery A/B G6 ACCEPTANCE NOT ESTABLISHED.**

## Acquisition and exact provenance

- Primary record: [mediaTUM 1765567](https://mediatum.ub.tum.de/1765567); paper [Bilfinger et al. 2025, npj Clean Energy](https://doi.org/10.1038/s44406-025-00010-8).
- Downloaded through the repository's official public Nextcloud share `https://dataserv.ub.tum.de/index.php/s/m1765567` with a public-share session cookie; no account credentials, personal identifiers or research-access agreement submitted.
- The 305,568,300-byte ZIP included 21 Feather measurement files and 8 other release files with a publisher-supplied `checksums.sha512`.
- **All 29 individual source members were byte-verified against the internal publisher SHA-512 list** via `scripts/audit_bilfinger2025_defect.py`. No source data were committed or included in CI artifacts.
- **Do not pin the outer ZIP SHA-256:** the server dynamically rebuilds the ZIP; separate official downloads of identical size produced different outer ZIP hashes. The member-level SHA-512 list and the actual Feather SHA-256 are the durable data checks.
- Original public defective-cell case `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect`, raw Feather length **12,672,426 bytes**.
- Actual raw Feather SHA-256: `44ea537f46defb9fd6cd8cbe6cbc84a82b69ee3f99a559e337034cfddc1654d3`.
- Publisher's internal SHA-512 for the exact same Feather:
  `1c67e6fa8c1ca285ba0d827f40006f1619ceae490e86a194a26474a2200af2da4e392e7b69ff5cb3993f0cc2a9114c6f20861dd017dab2f2a6363c6e6e7bb60f`.

## Directly audited measurement availability

| Field | Observed value | Interpretation |
|---|---:|---|
| Source rows | **69,408** | Measurements **within one physical vehicle recording**, not 69,408 vehicles or independent faults |
| Source columns | **139** | Existing Feather schema |
| `cell_voltage_N` channels | **108** | Voltage of 108 series positions (VW 108s2p; not 108 independently diagnosed failures) |
| Finite cell-voltage values | **7,496,064 / 7,496,064** | None missing or nonfinite within the inspected cell-voltage matrix |
| Pack `U` | 370.25–448.75 V | Observed sample range; not a configured HealthCar alarm range |
| Pack `I` | 2.61–4.10 A | Charging current in this particular recording |
| BMS `SOC` | 2.4–96.0 % | This is **SoC**, not reference SOH |
| Source `Q` | 0–131.3357 Ah | Source's derived integrated charge, **not** a verified independent reference capacity or SOH label |
| Elapsed `time_s` | 0–140,681.71 s | Within-recording elapsed time, **not** the date when defect began |
| Within-row (max-min) cell-voltage spread | median **0.013 V**, p95 **0.038 V**, max **0.074 V** | Descriptive quality/feasibility signal; **not** a trained fault detector or a calibrated threshold |

## Paper-grounded diagnosis and limitations

The original 2025 paper calls the **second VW ID.3** a vehicle with **a defective cell** whose early voltage cutoff limits available pack performance (Fig. 4d). This is a genuine **paper-identified faulty case**, but the local QA did **not** independently validate a repair receipt, confirm onset time or establish the timestamp at which the defect became predictable. The article states the standard full-voltage-window SOH procedure **cannot be applied** if the defective vehicle fails to reach that voltage window. We have **not** fabricated such a SOH label.

### What this does not demonstrate

- No frozen HealthCar Battery A detector was run on the source. There are **no** model scores, ROC-AUC, sensitivity, FPR, predictive horizon, RUL or probability of physical failure.
- No independent vehicle-level normal controls or separate blinded test cohort were audited.
- No TUM CUPRA crosswalk to the existing HealthCar Thermal aliases `CUP2-CUP5` has been proven. Repeated TUM papers/recordings cannot be counted as independent physical cars merely because file names differ.
- Capacity estimation / SOH data need a compatible, source-justified reference window and independent evaluation; the source's `Q` is not automatically true SOH.
- The source may enable **a bounded case-study of physically observable cell-voltage asymmetry and early cutoffs**, once a frozen, source-compatible feature protocol and appropriate controls are justified.

## Reproduce on an authorized local original ZIP

```bash
python -m pip install pyarrow==26.0.0 pandas==2.2.3 numpy==2.3.5

python scripts/audit_bilfinger2025_defect.py \
  --archive /path/to/original_public_mediaTUM_1765567_release.zip \
  --output /path/to/new_metadata_only_faulty_id3.json

python -m pytest -q tests/test_bilfinger2025_defect.py
```

Outputs report source aggregate metadata only. The source is open research data; review its actual licensing and citation obligations separately before any redistribution. Our original raw ZIP, vehicle measurement rows and source files are **not** included in GitHub.

**Next research gate:** construct an *out-of-sample* physical EV reference/control set and verify original onset/service labels, or scope this strictly to measured signature detection with transparent one-case limitations. G6 independent physical-EV evaluation remains open.
