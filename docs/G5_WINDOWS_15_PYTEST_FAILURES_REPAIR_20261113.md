# Windows Python 3.12 G5 root pytest gate: 801 passed / 15 failed — repair checkpoint

**Date:** 2026-11-13. This documents the actual user's Windows console result, not a GitHub Actions or scientific G5 run.

## Observed

- Full original five-package SHA preflight: `ready`, **5/5** actual original ZIPs verified, all 8 pinned distributions including `thrift==0.25.0` match.
- Local root `python -m pytest -q`: **801 passed, 15 failed, 14 skipped**, five warnings, 57.27 seconds.
- Safe launcher aborted *before any original model execution*: `Local source-only pytest gate FAILED`.
- **Do not report G5 12/12, a complete two-run G6, or independent physical EV validation.**

## Diagnosed failures and bounded repairs

1. **3 Windows symlink privilege failures**: attempts to construct deliberately unsafe test symlinks raised `WinError 1314` before production rejection could be exercised. Preserve production rejection unchanged; now skip only the symlink-creation subcase when Windows explicitly denies that privilege. The same-path comparison test still exercises denial before the optional symlink case. No global skip or disabled archive security.
2. **1 Windows ZIP separator failure**: ZIP name `Package\\escape` became a benign `Package/escape` before rejection due to `ZipInfo` platform normalization. The fixture now writes the deliberate original ZIP entry bytes via a raw member-name override; production `extract_package` checks `ZipInfo.orig_filename` **and** normalized name before any extraction. This is an actual Windows archive-inspection hardening.
3. **6 synthetic offline G5/G6 comparison failures**: fixtures maintained a hand-copied list of installed distribution names that predated the new mandatory Thrift dependency. Synthetic, otherwise properly attested runs were rejected for missing `dependency_versions.thrift`. Populate the fixture from the *same frozen* `REPRODUCIBILITY_DISTRIBUTIONS` contract; do not relax the production completeness check. In the legacy-metadata negative test, read and write UTF-8 explicitly to avoid Windows CP1251 decoding failures.
4. **1 Thermal fault-injection test failure**: the synthetic model bundle fetched `FEATURES` indirectly from the `ThermalSessionRuntime.__init__` globals. Its monkeypatch deliberately replaced this runtime class and made the lookup invalid. Use the original `thermal.FEATURES` module constant; model features and runtime state behavior are unchanged.
5. **2 saved research playback fixture failures**: older Windows checkouts can convert *byte-hashed* sample `*.jsonl` input from LF to CRLF and violate the scenario's pinned SHA, yielding `source hash mismatch: battery_01`. Restrict Git's forced-LF policy to `examples/research_replay/*.jsonl` rather than datasets. Test copies may normalize CRLF **only after verifying** their restored LF bytes match the existing pinned manifest SHA; production playback still refuses untrusted inputs and does no normalization.
6. **1 Thermal historical eligibility fixture failure**: a smaller synthetic source correctly passed per-horizon injected expected counts, but its total was hardcoded to the genuine original **169,208**, contradicting the fixture. Total now equals the sum of the **per-horizon exactly enforced expected counts**; the actual original counts (51,709 + 46,704 + 40,227 + 30,568) still sum to **169,208**, independently asserted by another test. No retrospective target or label count is weakened.
7. **1 BMW 8-trip synthetic receipt failure**: `Path.write_text` implicitly converted JSONL LF to CRLF on Windows but the mocked source attestation hashed the unconverted UTF-8 bytes, so the correct SHA guard rejected it. Emit exact `write_bytes(encoded.encode('utf-8'))` in the mock, not in any original data/model.

## Independent available local structural checks

- ZIP central-directory member written with the raw unsafe backslash name remains detectable.
- Original Thermal horizon-count sum remains **169,208**.
- Authenticated LF JSONL hash differs from altered CRLF bytes and only matches after explicitly checked *test-fixture* restoration.
- BMW mock's source JSONL digest matches exactly serialized bytes.

These are four focused source-level checks on Linux; **this branch has not run the full 830-case Windows suite**. A new user's Windows run is necessary before claiming the test gate PASS.

## Re-run after merge

From Windows CMD with the real pinned original ZIPs already downloaded:

```cmd
cd /d "%USERPROFILE%\Documents\HealthCar_G5_repo"
git pull origin main
powershell -ExecutionPolicy Bypass -File ".\scripts\run_g5_g6_windows.ps1" -PackagesDir "%USERPROFILE%\Documents\HealthCar_original_zips" -OutputRoot "%USERPROFILE%\Documents\HealthCar_g5_two_runs_003"
```

The launcher automatically runs the exact pinned dependency installation, immutable ZIP preflight, complete root pytest gate, then two actual original-source 12-step runs if tests pass. A fresh output directory is required; never overwrite or promote incomplete evidence. GitHub-hosted Actions runner allocation (Issue #18) remains a separate problem.
