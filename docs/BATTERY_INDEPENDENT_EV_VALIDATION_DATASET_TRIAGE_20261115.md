# HealthCar Battery EV Validation — Independent External Dataset Triage (2026-11-15)

## Status and decision

**NO EXTERNAL BATTERY FAULT DATASET APPROVED FOR A SCIENTIFIC PASS.**

The 347 original NC2023 vehicles (brand1/brand2/brand3) have already
been exposed in historical model development. A fresh original-source
final-development fit and subsequent smoke check are useful, but
**not** independent incident-level vehicle validation. No public
external dataset may be quietly converted into an independent
PASS unless the data and outcome provenance have been audited.

This investigation uses current **public dataset papers and publisher
catalogues**, not downloaded raw source archives. Statements about
individual columns, vehicles or labels that require reading those
archives are marked unverified.

## Candidate priority and incompatible alternatives

### P1 — Cao et al., 2025, real-world online EV safety diagnosis

- Original peer-reviewed paper:
  https://www.nature.com/articles/s41467-025-56832-8
- Original public archive:
  https://zenodo.org/records/10656500
- Author statement: approximately **18.2 million frames from 515
  vehicles**, 30-second sampling; manufacturer groups DTI/QAS/GIS;
  four safety fault classes **thermal runaway, electrolyte leakage,
  internal short circuit, excessive aging**. Authors say fault-case
  labels were assigned retrospectively by product engineers following
  disassembly/characterization. **Publisher archive is ~38.1 GB.**
- Metadata caveat: the independent public-field-data catalogue counts
  **514 released passenger EVs**, whereas the paper states 515. Do
  not silently select one count: reconcile identifiable released EV
  IDs, duplicate IDs and sample eligibility from the actual archives.
  Catalogue: https://astrolabe-analytics.github.io/public-battery-field-data/dashboard/
- Candidate because actual on-board BMS measurements, cell-related
  data and incident labels appear closer to the NC2023 source setting
  than charging-station-only curves.
- **NOT APPROVED YET:** Must audit exact column units, timestamp
  continuity, 128x8 snippet construction, vehicle-level fault/normal
  adjudication and number of physically distinct vehicles. Check
  positive AND negative cases per source profile and verify there is
  no NC2023 source overlap. Confirm 30-second samples can be
  represented without interpolation or inventing min/max cell voltage
  and temperature. Any new sensor schema or adapted feature extractor
  creates a **separate transfer experiment**, not automatic v11
  acceptance.
- Low-volume first step: inspect publisher metadata and smallest
  reported GIS.zip archive (~389 MB), **without fitting** on labels,
  and compare the eight required channels and known vehicle IDs.
  Presence of both classes and correct channels must be checked
  before considering full ~38GB transfer.
- Historical original feature names: volt, current, soc,
  max_single_volt, min_single_volt, max_temp, min_temp, timestamp.
  Do **not** confuse pack voltage and single-cell voltage or
  substitute unsupported temperatures.

### P2 — Xie et al., 2026, light-electric-vehicle battery faults

- Public field catalogue:
  https://astrolabe-analytics.github.io/public-battery-field-data/dashboard/
- Catalogue reports **271 light-electric-vehicle battery packs**
  (LFP), **116 reported/labeled faults**, with files on Zenodo.
- Different vehicle category and battery chemistry; independently
  scored diagnostic transfer is possible only after raw-schema and
  label checks. It cannot be treated as direct same-domain
  passenger-EV v11 validation. **NOT APPROVED.**

### P3 — Shenzhen charging-station fault warning

- Paper: https://www.nature.com/articles/s41467-025-67703-7
- Authors report 21,175 charge sequences covering 10,154 EVs,
  acquired at 30 stations, with fault/normal examples. Their
  observations are at charging-station level. **They explicitly say
  cell voltages are absent**; rare per-vehicle historical traces
  are also limited. Published count is not interchangeable with
  the public-field-data catalogue's processed session count.
- **INCOMPATIBLE WITH FROZEN 324-FEATURE SOURCE PROFILE**, as its
  core max_single_volt and min_single_volt channels are missing.
  No fabricated or pack-voltage substitutions permitted. Dataset
  may be considered separately for the Charging component with
  a newly preregistered input contract, not as a v11 EV Pass.

### P4 — EVBattery, 2026

- Public catalogue:
  https://github.com/Astrolabe-Analytics/public-battery-field-data
- The catalogue explicitly provides a **Zhang2023-vs-EVBattery
  cross-dataset overlap scan** requiring all six original
  battery-brand/dataset archives. Therefore, do not presume these
  are independent unseen vehicles. The degree and identity of
  overlap cannot be asserted without actual six-archive scan.
- **BLOCKED ON OVERLAP AUDIT**; never use all EVBattery units as a
  clean external EV cohort by filename or publication alone.

### Other context — CATARC overheating event record

The user's CATARC alarm context involves a short pre/post
overheating window. Verified **matched normal controls, vehicle-level
IDs, incident adjudication, complete history and nonoverlap** have
not been demonstrated. This can support illustrative incident
review but not ROC-AUC, FPR, or vehicle-level recall gates.
**NOT APPROVED AS A FULL NEGATIVE/POSITIVE EV TEST.**

## Non-negotiable external-source admission checklist

1. **Immutable source:** publisher data/version, license,
   original archive SHA256, extraction script/code SHA and data
   custodianship are recorded. No unsourced copies.
2. **Vehicle identity + disjointness:** unique real EV grouping,
   complete source development IDs/fingerprints, snippet-level
   exact/near-duplicate checks, and explicit exclusion of known
   NC2023 development vehicles. Any unresolved overlap => STOP.
3. **Exact source-signal contract:** seven physical battery channels
   plus strictly increasing timestamps in (128,8) time-series
   snippets. Units, sensor scale and pack/cell semantics are
   verified against native metadata. Do not invent sensors,
   duplicate signals, relabel columns or silently interpolate.
4. **Label adjudication:** real physical fault, label timing, and
   verified normal/no-incident controls are available per vehicle.
   A charge-session flag is not automatically a physical-failure
   label. Unknown outcomes are unsupported, not negatives.
5. **Frozen trained model:** NC2023-derived trained model, scaler,
   thresholds and source-specific profile are frozen **before**
   opening external fault labels. Profile adaptation, new
   feature extraction or any threshold retuning is logged as
   a **separate transfer method**, not the frozen v11 pass.
6. **Independent scoring:** no test labels used for feature/threshold
   selection; full cohort denominator and abstentions retained.
   Required metrics computed at the appropriate **vehicle** level:
   ROC-AUC >= 0.75, fault recall >= 70%, FPR <= 10%,
   AP > fault prevalence, with explicit coverage/unsupported
   counts, and uncertainty intervals.
7. **Audit receipt:** provenance, model hashes, source mapping,
   event counts and fully qualified limitations saved in a
   separate, immutable research output. Model smoke on training
   and calibration EVs must never be rebranded as this receipt.

## Current blocker and proposed sequencing

A. Finish the **three-source original NC2023 development fit**
   and SHA + trusted-local saved-model smoke on user's Windows.
   This is separate from independent EV Validation.

B. Audit Cao **GIS smallest archive** source metadata and columns,
   fault case labels and per-vehicle grouping. Do not use labels
   for tuning. Reconcile 514/515 count and evaluate disjointness.

C. Only after a dataset passes every admission criterion, freeze
   the external evaluation protocol and score the candidate.
   If it is not compatible with v11 without reengineering,
   report **blocked transfer** and create a separate model/
   target specification; do not invent source-compatible data.

### Confirmed public sources

1. Cao et al., *Model-constrained deep learning for online fault
   diagnosis in Li-ion batteries over stochastic conditions*,
   Nature Communications 2025:
   https://www.nature.com/articles/s41467-025-56832-8
2. Cao Zenodo source files (38.1 GB):
   https://zenodo.org/records/10656500
3. Yang et al., *Privacy-preserving collaborative battery fault
   warning for massive electric vehicles by heterogeneous data
   from charging stations*, Nature Communications 2025/2026:
   https://www.nature.com/articles/s41467-025-67703-7
4. Public Battery Field Data catalogue (Masse, updated 2026):
   https://astrolabe-analytics.github.io/public-battery-field-data/dashboard/
5. Public source loaders and Zhang-vs-EVBattery overlap procedure:
   https://github.com/Astrolabe-Analytics/public-battery-field-data

## Structural pilot for Cao GIS.zip — implemented, but no archive executed

`scripts/inspect_cao_gis_archive.py` is an **offline read-only ZIP
inventory tool**. Its purpose is to triage the smallest original
Cao archive **without** extracting it, parsing external fault rows,
unpickling or loading unknown trained models, or claiming a
validated feature mapping.

Download the original **GIS.zip** file from the original
publisher Zenodo record (approx. 389 MB):
https://zenodo.org/records/10656500

From the updated PR #33 checkout, in Windows CMD:

```bat
python scripts\inspect_cao_gis_archive.py --archive "%USERPROFILE%\Downloads\GIS.zip"
```

Alternatively use a verified Python interpreter path or `py -3.12`.
The inventory script uses **only the Python standard library**.

Its JSON reports SHA256 of the local archive, file-extension counts,
total member count and at most 12 short CSV column header samples.
No observation rows are read or exported. If the ZIP contains only
binary data, the inventory will report the file types and **will
not deserialize them**. No real sensor signal is automatically
approved by coincidentally matching a header name.

**Successful structural inspection** status is
`ZIP_STRUCTURE_ONLY_EXTERNAL_EV_VALIDATION_OPEN`, with these
mandatory flags set to false:
`fault_labels_inspected`, `vehicle_nonoverlap_confirmed`,
`sensor_semantics_verified`,
`independent_battery_ev_validation`.
Malformed ZIPs, path traversal, symlink entries or missing local
files fail closed. It never modifies original archives.

Six synthetic archive tests were executed locally on Python 3.13.5:
**6/6 PASS** (header-only, pickle-only, unsafe paths, corrupt ZIP,
private row non-disclosure, and unapproved alternate ZIP name).
Exact committed Git blob identities equal the locally executed files:
`scripts/inspect_cao_gis_archive.py`
`15c0219b3f8718dd54a6182efd83094ea37a2181`;
`tests/test_inspect_cao_gis_archive.py`
`8b8523ea7a6b5c7cee0b1477ce220aa1986f3612`.
Together with the prior 87 source-only isolated regression
tests, local **93/93 PASS**. This does **not** cover all newer
fit/verify tests, Windows execution, or any real publisher ZIP.

The Windows `-TestOnly` gate now includes these six offline
structural tests. The optional Cao archive inspection is **not
automatically started** by original NC2023 development fitting.

## 15 November follow-up — Li et al. 2026 sparse-voltage data, NOT v11-admissible

A newly verified external source has closer fault-label relevance but a **different
sensor/input contract**:

- Li, Che, Onori, Li & Hu, *Cross-modal topology decodes battery faults from
  sparse voltage snapshots*, arXiv preprint dated 11 August 2026,
  https://arxiv.org/abs/2608.10825 .
- Authors report **99 in-service EVs**, 16.4 million field records,
  four fault types, and 500-second voltage snapshots. Published author metrics
  (accuracy .96, F1 .84) evaluate **their DeFault method**, not HealthCar;
  do not copy those numbers into a HealthCar validation result.
- Dataset record https://zenodo.org/records/18505707 was originally described
  as voltage snapshots, associated labels, and code (a nominal ~6.1 MB RAR
  was visible in earlier indexing). **The live Zenodo record checked on
  15 November is marked `Restricted`**, and its metadata shows modification
  5 November 2026. The updated record
  https://zenodo.org/records/19006180 also marks files restricted. Do not
  claim downloadable bytes, a known archive SHA-256, extracted labels or
  independent test evidence.
- **Compatibility verdict:** `UNVERIFIED_INDEPENDENCE_AND_INCOMPATIBLE_INPUT_SCHEMA`.
  The original Battery v11 expects seven real BMS channels plus timestamps
  in (128,8) snippets, not merely sparse voltage snapshots. Missing physical
  channels may **not** be filled with guessed or duplicated voltages.
- If legally accessible later, this source could support a **separately
  preregistered voltage-only external diagnostic or transfer experiment**
  after a vehicle-level overlap and fault-label adjudication audit. It is
  **not** eligible for frozen v11 external scientific PASS in its current
  documented form.

**Gates unchanged:** prioritize real original three-profile NC2023 fitting,
then a provenance/disjointness/input audit of Cao GIS; if Cao cannot meet
the exact frozen source signal contract, report an honest blocked transfer.
No independent physical EV fault cohort has been scored by HealthCar.

## 15 November independent-source metadata update — GIS archive preview and Changan field fleet

**Evidence tier:** public publisher landing pages and archive-tree preview only.
No archive was downloaded or opened in Python. No device IDs/labels were
inspected, and no compatibility or independence gate was approved.

### Cao GIS original ZIP — real public preview, still `SCHEMA_UNVERIFIED`

Official [GIS.zip archive tree preview](https://zenodo.org/records/10656500/preview/GIS.zip?include_deleted=0)
currently lists **41 numbered top-level groups** (`0` through `40`),
each exposing three `vin_1.pkl`, `vin_2.pkl`, `vin_3.pkl` files:
**123 listed pickle members** in this preview. This is **not a validated count
of physically distinct EVs**, incident classes or ground-truth cases;
the file names reveal neither sensor schemas nor timestamps, labels or
development overlap. The official publisher [record](https://zenodo.org/records/10656500)
lists `GIS.zip` ~389.4 MB with MD5
`2b4d5f9d0d045bbe5bb0318ea84f7e7e`, not SHA256.

- Next structural gate: download only from publisher to an isolated folder,
  read ZIP central-directory names/sizes/CRC safely without extraction,
  compare expected filename shapes and verify full published MD5/SHA256.
  Existing `scripts/inspect_cao_gis_archive.py` does **not unpickle**.
- A `.pkl` extension is **not** proof of a (128,8) BMS time-series schema.
  Never deserialize untrusted publisher pickle in the standard model-training
  environment. Inspect the author's published format/documentation first;
  if deserialization is legally/technically essential, use a separately
  sandboxed, resource-restricted offline examination with no credentials or
  valuable filesystem access.
- Metadata preview cannot prove labels, controls, fault timing, channel units,
  or that GIS 41 groups are disjoint from the original 347 NC2023 EVs.
  **Independent EV admission remains BLOCKED.**

### Changan IVST — 300 true field EVs, candidate *input-contract* transfer only

[Publisher's official Changan/IVST page](https://ivstskl.changan.com.cn/?p=2697)
documents 300 decommissioned fleet EVs (0.5–4 years of operation,
0–500,000 km), nominal 10-second telemetry, roughly 850 million records:
`terminaltime`, `soc`, `chargestatus`, `totalcurrent`,
`minvoltagebattery`, `maxvoltagebattery`,
`mintemperaturevalue`, `maxtemperaturevalue`,
`batteryvoltage` (list), `probetemperatures` (list),
`totalvoltage`, mileage and speed.

A subset of these appears *potentially physically relevant* to the
frozen eight-channel Battery v11 input contract, **but no per-channel unit,
cell-average derivation, exact array shape, vehicle independence, missingness,
charge-only filtering, or fault/control truth has been audited**. Do not
silently treat the list of cell voltages as a verified cell-voltage mean,
or use non-charging frames as direct NC2023 snippets without explicit contract
and domain checks.

The original site advertises a **100 MB sample** and 72 GB full CSV dataset,
but BOTH download links currently lead to forms requiring name, phone,
email, institution, research purpose and agreement to its data terms:
[sample application](https://ivstskl.changan.com.cn/?p=2799),
[full application](https://ivstskl.changan.com.cn/?p=3152).
No automated download bypass or unsolicited submission of the user's personal
information is appropriate. The publisher states academic use and CC
BY-NC-SA 4.0 attribution conditions.

**Scientific triage:** `METADATA_ONLY_INPUT_CONTRACT_CANDIDATE`; no
confirmed incident-level fault labels or matched healthy controls, so the
dataset **cannot currently produce recall/FPR/AUC scientific EV fault PASS**.
If a sample is legitimately obtained, first check raw field units and
128x8 schema feasibility, identity, data completeness and source overlap.
If only operational data are available, report coverage and abstention on
out-of-domain EVs as **unlabeled transfer**, not fault-detection validation.

### Not-valid substitutes despite fault-like labels

- An August 2026 [Mendeley EV fault dataset](https://data.mendeley.com/datasets/t42ynjk936/2)
  describes MATLAB-modelled rows with three inputs (SOC, temperature and
  voltage). It is not proof of real physically diagnosed fleet-vehicle
  outcomes, nor a compatible frozen 128x8 input.
- A 500-row Kaggle charging/thermal-runaway *table* has sparse
  one-minute session records. Do not represent synthetic/benchmark
  label classes or one-minute tabular rows as real 128-step/8-channel
  validated vehicle incident data.

**Current decision:** Cao GIS remains priority P1 for a *structural*
publisher-source pilot. Changan 100 MB sample is secondary P2 for an
*unlabeled input transfer* feasibility pilot **after authorized access**.
Neither qualifies for an external Battery EV PASS from metadata alone.

## 15 November: publisher-code-verified Cao input rejection and MDPI availability

A direct read of the **original publisher's public GitHub source**, rather
than relying on the Zenodo filenames, now establishes that Cao's preprocessed
examples are **not the original NC2023 eight-channel charging snippets**:

- Publisher code: [Cao et al. original `Train_.py`](https://github.com/crcaorui/Model-Constrained-Deep-Learning-for-Online-Fault-Diagnosis/blob/main/Train_.py).
  Original Git blob SHA-1 `8b82d6f8ddf24a7ac9d387e1c7fc8544e9c63a03`
  read through the connected GitHub API, not a reconstructed source.
  It defines **`INPUT_SIZE = 7`** for its LSTM and uses three files
  `vin_1.pkl`, `vin_2.pkl`, `vin_3.pkl` per test record, loading them
  via Python pickle. A model-constrained autoencoder transforms
  matrices with partitions of **2/110/110/3** and **2/110/110/4**.
  These are *algorithm-internal numerical shapes*, not an external
  published guarantee of matching timestamp/SOC/current/voltage/temperature
  fields, units, shape or labels.
- Official source [code repository](https://github.com/crcaorui/Model-Constrained-Deep-Learning-for-Online-Fault-Diagnosis)
  is publicly accessible and does **not** supply a verified, safe,
  non-pickle 128x8 schema conversion to NC2023.
- Confirmed **`NO_FROZEN_V11_INPUT_COMPATIBILITY`** for the supplied
  preprocessed LSTM/pickle representations without an independently specified
  raw-sensor adapter (not a blanket claim that the underlying original BMS
  devices cannot ever provide the fields). Do **not** silently shape-match
  7 to 8 by manufacturing an eighth channel. Consider as separate
  transfer/voltage-anomaly experiment after safe inspection and predeclared
  labels, not a frozen original v11 PASS.

An unusually close **published real-world label/schema description** was
also found: [Liu et al., Applied Sciences 2025, 15(11):5795](https://www.mdpi.com/2076-3417/15/11/5795).
Its study states **28,389 `(256,8)` charging observations** including
eight named BMS fields and independently confirmed manufacturer vehicle
faults. However the same paper's **Data Availability Statement says the
data are not publicly shared at this time**, and requests must be sent to
corresponding author Shaofan Liu. Thus a nearly matching field contract
does **not** imply the data/vehicle IDs/incident reports have been obtained
or that their preprocessing is independently compatible with HealthCar.
Admission verdict `SENSOR_FIELDS_CLOSE_BUT_SOURCE_RESTRICTED`.
No synthetic/recreated samples or screenshot-derived labels count as an
independent fault EV evaluation.

The original NC2023 public Figshare three `battery_brand*.tar.gz` are
**published processed charging snippets**, not the private raw
manufacturer telemetry: the [Zhang et al. Nature Communications 2023
Data Availability statement](https://www.nature.com/articles/s41467-023-41226-5)
explicitly says underlying raw EV data are protected and unavailable due
to privacy laws, while published *processed* EV data are public. This
distinction does not block reproducing the exact published NC2023 training
experiment; it limits claims about raw-sensor lineage and independent
incident truth.

**Result:** Original NC2023 downloads remain openly published. Cao GIS is
a large public labelled-field source but its published processed model
inputs are not automatically admissible to a frozen eight-channel v11
algorithm. Liu 2025 has the closest claimed feature contract but no
public download. Independent physical-EV external acceptance **OPEN**.
