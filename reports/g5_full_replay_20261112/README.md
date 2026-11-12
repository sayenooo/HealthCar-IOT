# G5 full twelve-step offline replay — 12 November 2026

**Decision: PASS for the offline research-component engineering runner.** This is a successful, source-separated, twelve-step verification checkpoint and associated bounded research demo. It is **not** full-vehicle integration, live operation, independent EV validation, or G6 scientific acceptance.

## Provenance and execution

- Original archives: all five `HealthCar_*_Package(2).zip` files recovered from the owner's project library; SHA-256 of each archive matches `components/research_packages.json`.
- Source checkout: private GitHub branch `feat/g5-source-aware-research-demo-20261112` at `5b4559318fdc80ac306ab79c35faeca01fc7c052` (temporary kit workflow subsequently removed; no research code changed by that cleanup).
- Environment: **Python 3.13.5**, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0, joblib 1.5.3, pyarrow 26.0.0, xlrd 2.0.1.
- **Environment caveat:** `requirements-integration.txt` documents Python 3.11/3.12. This real 3.13.5 execution passed; repeat in the documented interpreter for strict environment-conformant reproducibility if required.
- Original ZIP contents were not modified. Models were not refit or reselected for this run.

```bash
python scripts/run_component_checks.py \
  --packages-dir /path/to/the-five-pinned-original-zips \
  --work-dir /path/to/new-work-dir \
  --timeout 1800

python scripts/build_research_demo.py \
  --runner-dir /path/to/new-work-dir \
  --output-dir /path/to/new-demo-dir
```

## Step-by-step result

| Step | Verification status |
|---|---|
| battery | PASS, exit code 0 |
| motor | PASS, exit code 0 |
| motor_runtime | PASS, exit code 0 |
| inverter | PASS, exit code 0 |
| inverter_runtime | PASS, exit code 0 |
| thermal | PASS, exit code 0 |
| thermal_runtime | PASS, exit code 0 |
| charging_monitoring | PASS, exit code 0 |
| charging_session_risk | PASS, exit code 0 |
| charging_runtime | PASS, exit code 0 |
| interface | PASS, exit code 0 |
| result_adapter | PASS, exit code 0 |

Runner final `summary.json`: `status=passed`, 12/12 step statuses `passed`, `fully_integrated=false`, `ev_component_acceptance_changed=false`, and no stream-integrity error.

## Verified runtime result evidence

| Component | Newly computed runtime records | Available | Unavailable | Notifications | Scope |
|---|---:|---:|---:|---:|---|
| Battery | 555 | 547 | 8 | 6 | BMW road-voltage window monitoring |
| Motor | 8,484 | 8,449 | 35 | 80 | Laboratory bearing state and future vibration indicator |
| Inverter | 1,244 | 1,196 | 48 | 16 | Four laboratory IGBT devices |
| Thermal | 362,316 | 214,891 | 147,425 | 206 | Four CUPRA Born, 90,579 causal snapshots |
| Charging | 560,329 | 557,534 | 2,795 | 15,020 | Controlled current plus 155,841 post-session risk results |

**Total normalized runtime records: 932,928.** These are not 932,928 distinct vehicles, faults, or independent test examples; many are predictions/horizons, statuses, and repeated source observations.

Additional separately verified facts:

- Battery: 8 BMW trips; 555 runtime records, all matching the saved frozen-reference comparison.
- Motor: 8,449 available saved references matched.
- Inverter: 1,244 archived results reproduced, with 48 unavailable forecasts.
- Thermal: all **169,208** archived available reference results match; causal feature-quality states also match; additional forecasts are not newly validated test examples.
- Charging: all **557,534** archived available results reproduced; **441,072** session-history rows checked against raw data.
- Legacy interface audit: **776,301** saved events, five components present, passed.
- Task-aware legacy result adapter: **776,301** saved events, five components present, passed.
- Bounded research-demo generation: PASS, with its own `README.md` and `summary.json`.

## Bound SHA-256 of the five newly computed runtime streams

These SHA-256 values are stored in the successful runner checkpoint and were reverified by `build_research_demo.py` before producing the demo:

| Runtime | SHA-256 |
|---|---|
| battery | `133e9687b1aee7089f20785174cf24b3daeed9e3453dc72696eaec8c10b370a3` |
| motor | `1d37f81d8b042e7eaef8ada128aeebead86085a22c81085478b159639b26db9e` |
| inverter | `27a712f29eceb331b57fa6b3259562bd2a74eac4d56d9d4b0f40d05ca687cd3f` |
| thermal | `d74d92472a8cf3de563d034f65596ec879c98de0d7799529975320c1bf0799dc` |
| charging | `0211a3fe390df350a1ef592b8f5e67e115c8a7cd0bed38d719f6305b9adeca8b` |

## What this does not establish

1. The five source domains **do not describe one physical EV**. Separate laboratory assets, road vehicles, recordings, and charging posts must not be joined into a fictitious owner/vehicle health state.
2. Full-vehicle integration remains `false`. No real-time OBD/vehicle connection or physical-failure probability was verified.
3. Battery NC2023 brand2/brand3 anomaly validation and genuinely independent physical-EV acceptance remain open.
4. Motor/Inverter hardware fault diagnosis, Thermal cooling-system failures, Charging hardware failure attribution and unseen-station validation remain open.
5. A 12-step engineering PASS is not a G6 scientific result or a deployment claim.

**Next gate:** preserve this checkpoint, repeat on Python 3.11/3.12 if strict environmental reproducibility is needed, then build a genuine-EV source-aware replay/owner-facing demonstration with independent dated fault/service evidence. Keep unavailable states, clocks and asset identity separate until a real single-vehicle data source exists.
