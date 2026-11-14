# Battery DTI/GIS/QAS — author clarification request (UNSENT)

**Status:** prepared only; no external email or GitHub comment sent.

**Verified corresponding author:** Shichun Yang, Beihang University, yangshichun@buaa.edu.cn (published correspondence for Cao et al., *Nature Communications* 16, 1651, 2025: https://www.nature.com/articles/s41467-025-56832-8).

**Source dataset:** Cao et al., https://zenodo.org/records/10656500 (515 EVs, 18.2M BMS frames claimed across DTI/GIS/QAS). The previous partial GIS audit covered 41 anonymous groups and found no per-group/time fault crosswalk; DTI first source preview found ambiguity around normalized feature blocks and cell count. This request is to validate source contract, not for authors to certify our ML results.

## Draft to send with author's permission

**To:** yangshichun@buaa.edu.cn

**Subject:** Request for BMS feature schema and fault-label mapping — HealthCar academic EV validation

Dear Professor Yang,

I am an Information Systems undergraduate working on HealthCar, an academic research prototype for electric-vehicle battery health monitoring and predictive maintenance.

I read your 2025 Nature Communications paper, *Model-constrained deep learning for online fault diagnosis in Li-ion batteries over stochastic conditions*, and inspected part of the public Zenodo dataset (record 10656500). We want to evaluate an EV-battery anomaly detector on physically independent, correctly labeled vehicles without inferring fault labels from folder numbers or inspecting test outcomes before freezing the model.

Could you please clarify or point us to documentation for:

1. The exact DTI/GIS/QAS signal dictionary: channel names, units, voltage and temperature scales, time sampling and pack/cell tensor shapes (including differences between 85- and 110-cell examples).
2. Any preprocessing or normalization applied before export, ideally with the source code and train-fitted scaler parameters. Are 0–1 features normalized per vehicle, per subset, or with an independent training population?
3. The mapping of anonymized group IDs to physical vehicles and label tables, including binary/multiclass fault type, verification by engineers, and any available timestamps for fault onset or adjudication. We do not need VINs or any personally identifiable information.
4. Whether the publicly released GIS, DTI and QAS archives contain all necessary labels and whether the vehicles could overlap physically with the 347 EVs released by Zhang et al. (Figshare 23659323) or the older EVBattery Figshare 23301881 cohort.
5. If not public, could a de-identified schema/label crosswalk or a small independent labeled cohort be shared for academic evaluation under the appropriate conditions?

We will keep held-out outcomes sealed until our preprocessing, model, operating threshold and test protocol are frozen. We will clearly distinguish retrospective vehicle-level screening from prospective fault prediction.

Thank you for making this important research dataset available.

Best regards,
HealthCar research project
Undergraduate, Information Systems

## Evidence and next gate

- Do not send without the user's explicit instruction.
- If the author responds: audit attachments without loading serialized pickles unsafely; pin archive hashes; confirm physical EV identity, units, label meaning and only-pre-outcome features.
- If confirmed compatible: freeze single classifier and threshold, then evaluate genuinely new EVs once.
- If unresolved: keep independent-EV Battery acceptance OPEN and investigate other data, including voltage-identified battery-swap fleets only as a **different** source-domain study, not as passengers' EV equivalent.
