# Cao et al. Zenodo record — source-metadata audit (13 November 2026)

**Executed against the live official Zenodo REST API:** `https://zenodo.org/api/records/10656500` in an isolated GitHub Actions job (Python 3.12). The metadata-only validator returned **PASS: 7/7 pinned ZIP entries**.

- Record DOI: `10.5281/zenodo.10656500`; Zenodo license identifier `cc-by-4.0`.
- Zenodo JSON payload SHA-256: `1700a36da5f59ef34b5836f6746e3122a2afb3e4e58d7f9ef959afb88a5fc4da`.
- Publisher-reported ZIP totals: **38,063,456,304 bytes** (38.063 GB decimal), spanning DTI.zip, GIS.zip and five QAS ZIPs.
- File names, MD5 strings, and archive-size fields matched the pinned original Zenodo registry for all seven files. Full per-file published MD5 are in `docs/CAO_ZENODO_SOURCE_GATE.md`.
- **NOT EXECUTED:** downloading ZIPs; verifying actual ZIP byte contents; reading all vehicles/labels; source unit/clock verification; external model training or scoring; EV independence; G6 scientific acceptance.

## Source-domain limitations
The official paper describes 515 EVs, 18.2 million entries and four mechanisms (TR/EL/ISC/EA); the released data's identity and label semantics remain unverified in HealthCar. The existing HealthCar 29 October DTI vehicle-0 numeric audit comes from **this same Zenodo record**; it must not be counted as fresh unseen-vehicle evidence.

The separate Public Battery Field Data curator reports 514 released vehicle folders and binary per-vehicle labels without fault onset timestamps. These are curator-derived observations, not reproduced by our metadata-only check. See [source gate](../../docs/CAO_ZENODO_SOURCE_GATE.md).

**Current decision:** `METADATA_MATCHED_ARCHIVES_NOT_DOWNLOADED`. A source's published checksum is not proof of independently verified raw data. **Battery G6 acceptance remains false.** No original data, VINs, binary model artifacts or raw time series were committed.
