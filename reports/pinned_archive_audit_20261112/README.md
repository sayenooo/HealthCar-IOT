# HealthCar — pinned archive verification checkpoint (12 November 2026)

## Scope and status

The original five research ZIP archives from the project file library were materialized in a separate working container and individually compared byte-for-byte using SHA-256 against `components/research_packages.json` on `main`. **All five matched.**

This record is **not** a completed 12-step integrated runner, not proof of a new independent EV validation cohort, and not a G6 scientific acceptance. Three source-package verifications were rerun using the scripts distributed within the original archives rather than the latest repository runtime overlays.

## Original archive integrity

| Component | Pinned archive filename | SHA-256 | Source package checksum |
| --- | --- | --- | --- |
| Battery | `HealthCar_Battery_Completed_Research_Package(2).zip` | `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6` | PASS |
| Motor | `HealthCar_Motor_Research_Experiments_Package(2).zip` | `d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472` | PASS |
| Inverter | `HealthCar_Inverter_Completed_Research_Package(2).zip` | `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343` | PASS |
| Thermal | `HealthCar_Thermal_Research_Package(2).zip` | `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4` | PASS |
| Charging | `HealthCar_Charging_Research_Experiments_Package(2).zip` | `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160` | PASS |


### Intra-archive manifest verification

Additionally, the `EVIDENCE_SHA256.json` manifest inside each archive that has one was checked against **every** member it references, using the extracted byte content from the original ZIP:

- Battery: **74/74** member hashes matched.
- Motor: **117/117** member hashes matched.
- Thermal: **66/66** member hashes matched.
- Charging: **95/95** member hashes matched.
- Inverter: no `EVIDENCE_SHA256.json` in this pinned ZIP; its complete archive SHA-256 matched the registry, and the 109 source numerical checks passed.

Total: **352/352** referenced member hashes matched across the four archives that include the file-level manifest. This is an integrity check, **not** a substitute for model execution or independent scientific validation.

## Independent original-package execution

| Component | Command after extraction into a fresh work directory | Outcome | Evidence |
| --- | --- | --- | --- |
| Battery | `python HealthCar_Battery/scripts/run_battery.py` | PASS; 43 checks, 55,843 BMW raw rows, 555 full BMW windows, 2,403 saved-contract events, NASA/CALCE reproduction reported PASS | `HealthCar_Battery/results/battery_execution_summary.json` |
| Motor | `python HealthCar_Motor/scripts/verify_motor_execution.py` | PASS; 55 core + 17 independent checks = 72 | `HealthCar_Motor/results/models/verification_summary.json` |
| Inverter | `python HealthCar_Inverter/scripts/verify_inverter_execution.py` | PASS; 109 independent numerical/replay checks, 1,244 events | `HealthCar_Inverter/results/models/verification_summary.json` |
| Thermal | Not rerun locally | BLOCKED; pinned archive verified, but `pyarrow==26.0.0` unavailable in this container | No new verification result |
| Charging | Not rerun locally | BLOCKED; pinned archive verified, but `pyarrow==26.0.0` unavailable in this container | No new verification result |

Execution environment was **Python 3.13.5**, NumPy 2.3.5, pandas 2.2.3 and scikit-learn 1.8.0. The documented integration runner requires Python 3.11 or 3.12; these independent checks do not replace that version-pinned integration run.

### Result artifact digests (SHA-256)

- Battery `results/battery_execution_summary.json`: `47ae179282641d07e8598a94cbc0474ca56e0ed3c9a27f8f089277b3cfa27f45`
- Motor `results/models/verification_summary.json`: `ea3795b18e0cd57716034e3b42dab1556711ae81909b17ee12288830cb33dcf8`
- Inverter `results/models/verification_summary.json`: `c02974422bdbd543be16d62fb03a4d43797f2f32572abd1546a4322e1fb31244`

These output digests apply to the above local execution environment; they are not cross-Python-version model-acceptance hashes. The original ZIPs were not mutated. The source verification scripts operated on extracted copies only.

## Full G5/G6 gates still open

1. Run `scripts/run_component_checks.py` from a complete current repository checkout, in Python 3.11/3.12 with `requirements-integration.txt`, on all five pinned archives. Ensure **all twelve** steps report PASS.
2. Build `scripts/build_research_demo.py` against that successful runner directory, retaining asset/source/time-domain identities.
3. Test end-to-end source-aware sequential operation, invalid/missing input recovery and user messages; still do not call this a validated one-car diagnosis.
4. Obtain compatible independent physical-EV evidence with fault/service outcomes and perform component-specific validation. Laboratory/road source cohorts must remain distinct.

No datasets, model binaries, or source recordings were committed as part of this checkpoint.
