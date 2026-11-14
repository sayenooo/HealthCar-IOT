# HealthCar G5: read-only original ZIP source and CRLF audit — 14 November 2026

**Scope:** Original-archive SHA-256 and reference JSONL byte-level verification only. This evidence does **not** execute frozen models, validate full G5 12/12, close G6, or establish EV fault science.

## Original archive identities

The five actual original research ZIPs were accessed in the private user Library, copied into the temporary research environment, and hashed **as raw archive bytes**. Each matches `components/research_packages.json` exactly. The archives themselves were not modified or committed.

| Component | Archive SHA-256 | Match |
| --- | --- | --- |
| Battery | `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6` | PASS |
| Motor | `d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472` | PASS |
| Inverter | `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343` | PASS |
| Thermal | `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4` | PASS |
| Charging | `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160` | PASS |

## Exact original JSONL reference evidence

The listed reference members were read directly from each ZIP without writing replacements. All had **zero CRLF pairs**; they use LF line delimiters.

| Original member (within component archive root) | Records (LF count) | Exact original SHA-256 |
| --- | ---: | --- |
| Thermal `results/healthcar_common_results.jsonl` | 205393 | `ee108549a37e64b6ca341def83eb3e34a12527ff1cdbf18b9c33cf925da2d622` |
| Charging `results/monitoring/healthcar_charging_results.jsonl` | 402971 | `8c7d45fb81d825a46981caf98a0658b3ffc5926d51640c700f6d31ba40558632` |
| Charging `results/session_risk/healthcar_session_risk_results.jsonl` | 155841 | `bca2a17b5405ba7911c61b1a573565e03dbd7b8530b82f7fc6f62edbe00535a7` |

For the specific **Charging session-risk** historical `_007` error, converting every original LF byte to CRLF changes its SHA-256 to `e23a3ac92b67f0012d15a9e00b4669909b507a08b7003cc5e0aa7e3d622a0b1c`. This is a **simulated newline conversion hash** of original reference bytes, **not** a claim that the old `_007` emitted this digest. The original `_007` output must be compared before concluding that *only* newline conversion caused its mismatch.

## Engineering implication

The exact-source evidence supports treating uncontrolled Windows newline translation as a plausible root cause of the historical `Package hash mismatch: results/session_risk/healthcar_session_risk_results.jsonl`. Draft PR #30 pins `newline='\\n'` in all three affected frozen JSONL exporters; separate explicit UTF-8 readers avoid locale drift. The strict original SHA integrity gates remain enabled. Do not normalize old output files or modify source ZIPs to hide failures.

Next, inspect the old Windows `_007` output **read-only** using `scripts/diagnose_g5_windows.py --output-root ... --packages-dir ...`, then run fresh complete original 12-step G5 twice on pinned Python 3.12 and compare both streams/provenance. Confirm `status=matched`, `runs_completed=2`, and `do_not_consume=false` before declaring scoped engineering reproducibility.

**Limitations:** The audit environment is Python 3.13.5 without the canonical Python 3.12 and exact pinned `pyarrow`/`xlrd` packages. The canonical G5 model/test launcher was **not run** in this audit; the legacy Windows `_007` output files were **not available** here. Scientific independent EV failure validation is still open.

## Reproducible offline reference anchor audit (14 Nov follow-up)

A standalone stdlib-only verifier was added as `scripts/audit_g5_archive_anchors.py`. It checks all **five original archive SHA-256** from the repository's frozen registry and confirms the **three exact original Thermal/Charging JSONL member digests, LF termination, and zero CRLF** against the frozen runtime source manifests. It reads the original ZIPs as immutable binary streams; it does not extract/rewrite source datasets or deserialize any frozen model.

```powershell
& "$env:LOCALAPPDATA\HealthCar-g5-pinned-python312\Scripts\python.exe" .\scripts\audit_g5_archive_anchors.py --packages-dir "$env:USERPROFILE\Documents\HealthCar_original_zips"
```

**Observed in the local research environment** with the original five private library ZIPs: `status=passed`, `verified_original_archives=5`, 3/3 reference streams matching, and 0 original CRLF pairs. Also ran the new standalone synthetic unit tests: `6 passed` using Python 3.13.5, without model libraries. These checks are source-only and not the canonical Windows G5 or two-run G6 acceptance.

The script deliberately returns `canonical_g5_12_of_12=false` and `g6_reproducibility=false`, even on passing source evidence. The exact previous `_007` emitted file hash remains unavailable here; do not label the historical failed run as repaired without verifying its bytes.

## Additional byte-serialization spot check

From the **same immutable original ZIP members**, sampled the first record and every 256th record plus each final record, then parsed and re-encoded using `json.dumps(..., ensure_ascii=False, allow_nan=False) + "\\n"` and UTF-8. This is **not** frozen model execution; it checks representation only.

| Original member | Total original records | Byte-identical reserialization samples | Mismatches |
| --- | ---: | ---: | ---: |
| Charging monitoring | 402,971 | 1,576 | 0 |
| Charging session risk | 155,841 | 610 | 0 |
| Thermal | 205,393 | 804 | 0 |
| **Total** | **764,205** | **2,990** | **0** |

This strengthens the archived LF/UTF-8 explanation, but is *not* proof the failed original Windows `_007` output differs only by newlines; that specific generated file was not available to compare.


## Complete (not sampled) JSONL byte roundtrip — additional source-only check

The optional **`--full-jsonl`** mode on `scripts/audit_g5_archive_anchors.py` has now been executed on all five original immutable ZIPs. It re-opens the three pinned JSONL archive members, parses *every* archived line and re-serializes with `json.dumps(obj, ensure_ascii=False, allow_nan=False) + '\n'` encoded as UTF-8. It compares each original line byte-for-byte and checks the source/reference hash again:

| Frozen original JSONL | Records fully checked | Byte mismatches |
| --- | ---: | ---: |
| Charging monitoring | 402,971 | 0 |
| Charging session risk | 155,841 | 0 |
| Thermal | 205,393 | 0 |
| **Total** | **764,205** | **0** |

Executed on Python **3.13.5** (stdlib-only) with original user-Library source archives; **5/5** archive integrity, **3/3** full JSONL byte roundtrip, and 8/8 standalone synthetic/regression tests PASS. The old 2,990 sampled-record check above is superseded by this complete reference-content check.

To reproduce on the existing pinned Windows environment, run from repository root, with the correct private ZIP directory path:

```powershell
& "$env:LOCALAPPDATA\HealthCar-g5-pinned-python312\Scripts\python.exe" .\scripts\audit_g5_archive_anchors.py --packages-dir "C:\path\to\five\original_zips" --full-jsonl
```

These PASS labels apply **only to the source archive/serialization checks**. The script explicitly returns `canonical_g5_12_of_12=false` and `g6_reproducibility=false`. It does not recompute any frozen model prediction, run the canonical G5 runner, or verify the old emitted `_007` Windows file bytes; those acceptance gates remain open.


## Confirmed integration path for Windows newline fixes

Examined the immutable original Thermal and Charging ZIP files **read-only**: each of the three archived exporters (`thermal/scripts/verify_and_export.py`, `charging/scripts/verify_monitoring.py`, `charging/scripts/verify_session_risk.py`) lacks the explicit `newline='\n'` argument. This is the historical portability defect pattern.

The current PR #30 `components/research_packages.json` has all three corrected exporter paths in their corresponding component `overlay_paths`. `scripts/run_component_checks.py` calls `overlay_code(component, package, registry)` after extracting each original ZIP, copies each listed repository exporter to the **isolated working copy** with `shutil.copyfile(source, target)`, and only then constructs and executes the 12-step verifier chain. The original SHA-pinned ZIP files remain unmodified.

Added regression `test_fixed_lf_writers_are_overlaid_before_original_model_runs` in `tests/test_g5_windows_pinned_reference_text_io.py` to prevent future removal or misordering of these overlays. This new integration-static test has **not yet been executed** on the full repository checkout in this session; the separately executed 8 standalone anchor-audit tests remain PASS.

**Still no conclusion about the exact _007 generated bytes:** the old local Windows output cannot be read in this host. New full original-source G5 on canonical pinned Python 3.12 remains required to prove the candidate fix.
