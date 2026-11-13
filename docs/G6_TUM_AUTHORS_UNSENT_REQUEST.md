# UNSENT correspondence — TUM vehicle/pack source crosswalk for G6

**Draft only. Not emailed, not submitted, and no author reply or consent implied.**  
**Prepared:** 13 November 2026.

**To:** philip.bilfinger@tum.de — confirmed in the authors' [nature_soh repository README](https://github.com/TUMFTM/nature_soh/blob/main/README.md) and [npj Clean Energy correspondence listing](https://doi.org/10.1038/s44406-025-00010-8).  
**Cc (optional):** markus.schreiber@tum.de — confirmed in the authors' [UDS repository README](https://github.com/TUMFTM/electric-vehicle-uds-dataset/blob/main/README.MD).

**Subject:** Academic data-provenance clarification: CUPRA Born 349 vs UDS CUP1–CUP5 (HealthCar)

Dear Dr. Bilfinger and Dr. Schreiber,

I am working on HealthCar, a non-commercial student research project studying battery health signals and external validation for electric vehicles.

I have been using the openly published data associated with the following two TUM works:

1. Bilfinger et al. (2025), *Why we need a standardized state of health measurement procedure for electric vehicle battery packs*, mediaTUM 1765567. In particular, the published CUPRA Born **349** charging recording.
2. Schreiber et al. (2026), *Lab-to-field gap in battery aging studies*, publicly released TUM electric-vehicle-uds-dataset, with the **CUP1–CUP5** parquet aliases.

I am trying to avoid inadvertently treating repeated recordings of the **same physical vehicle or battery pack** as independent external test samples. Could you clarify the following, if your project records permit?

1. Is **CUPRA Born 349** from the Bilfinger study the **same physical vehicle** as any of the UDS dataset's **CUP1–CUP5**? A simple **yes/no/unknown** answer is sufficient. If it is the same, an alias such as `CUP2` or `CUP4` is enough; no VIN, full licence plate or personal information is needed.
2. If vehicle identity differs, could the **battery pack** still have been transferred or reused between these vehicles? A yes/no/unknown assessment is sufficient; we do not need serial numbers.
3. Does the Bilfinger CUPRA 349 source have an **independently verified healthy/fault-free status** for cell-voltage anomalies or cell defects at the time of its charging recording? If so, could you describe the diagnostic basis and observation period? If not, I will treat it as **health status unknown**.
4. For comparing the UDS and low-power charging datasets, is there a recommended source dictionary for `hv_soc` vs `SOC`, `hv_temp_min/hv_temp_max` vs `pack_temp_N`, and any important BMS scaling or sampling differences?
5. May I cite a **non-identifying yes/no overlap clarification** and any general measurement definitions in an open non-commercial academic provenance report, with attribution to you? If not, I can keep any reply private and report the independence status as unresolved.

We are **not** requesting raw private data, identifiers, commercial use, or access to internal databases. I have verified published source checksums for the four CUPRA UDS recordings used in HealthCar and the 2025 mediaTUM original files, but matching source file hashes alone cannot resolve vehicle identity between releases. Our current result is purely a **source coverage screen**, not a claim of fault-prediction performance.

Thank you very much for your time and for publishing these research datasets.

Best regards,  
HealthCar student research project  
KBTU / Sejong University exchange coursework

---

## How to use this draft safely

- Confirm the sender identity and whether both university affiliations should be stated in the final signature. This document is an editable template, **not an institutional endorsement**.
- Send personally after reviewing the content; the assistant has **not** sent it.
- Save any reply **privately**. Do not add VIN, full plate, owner information or verbatim private email correspondence to GitHub.
- If the authors explicitly agree, a public note may report a yes/no crosswalk with citation and timestamp; do not infer consent from silence.
- If no reply or no consent, keep the crosswalk **UNKNOWN** and exclude CUPRA 349 from any claim of independent EV evaluation.
- Even after a verified *no overlap* statement, separately validate physical health/outcome labels and preregister a frozen model evaluation before Battery G6 acceptance.
