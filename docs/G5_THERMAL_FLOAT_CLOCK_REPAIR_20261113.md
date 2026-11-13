# Original Thermal source-time precision bug: diagnosis and bounded repair (2026-11-13)

**Scope:** only the SHA-256-pinned original TUM CUPRA 10-second grid of 90,579 snapshots and its existing limited decoder `scripts/read_pinned_thermal_grid.py`. This is a source restoration correction, **not** model retraining, changed signals/targets, horizon resampling or external EV fault validation.

## Original failure reproduced with authentic source ZIP

Original Thermal ZIP SHA-256: `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`.

- Exactly **25/25 original verifier-required members** separately hashed and matched their immutable runtime-source registry, including the original processed 10-second Parquet grid, 16 frozen model bundles and archived output quality reference.
- The original Parquet grid was decoded with the SHA-pinned, source-specific Thrift/Snappy reader: **90,579 × 18**, **1,683 original sessions**, original per-asset row counts.
- Of **90,577** non-null `ambient_source_time` values, **67,612** have sub-microsecond nanosecond residues from storing epoch-nanosecond clocks in `float64` (representative `2022-11-21T08:43:23.023000064` rather than intended original `...23.023000`). The five source signals and their nominal sensor age values are unchanged.
- Original stateful verifier aborted on snapshot 2 of `CUP2_00000`: `stale_or_future_input != warmup`. Reason: `Timedelta.total_seconds()` is microsecond-resolution, and the floating-point difference can be fractionally **greater** than the original 1e-6 s absolute sensor-age tolerance.
- Correcting **only** `ambient_source_time` to the archived source's recorded microsecond precision makes the first five statuses match exactly: `insufficient_data, warmup, warmup, ok, ok`.

## Code and controls

The decoder now calls `original_source_timestamp(column, values)`: identical original `pd.to_datetime(...,unit='ns')` for all timestamps, with `.dt.round('us')` **only** for the original `ambient_source_time` column. It cannot decode an arbitrary substituted Parquet grid: the strict original full ZIP and grid-member hashes still gate access. Added `tests/test_thermal_pinned_float_source_clock.py` to check float64 precision residues, null preservation, strict chronology, non-ambient unchanged values and ≤0.5 microsecond rounding.

## Acceptance boundary

A fresh local complete original four-CUPRA stateful verifier has **PASSED** all **362,316/362,316 output events**, including original **169,208/169,208** available archived predictions and **all 36,185 archived source-quality status records**. **Source SHA-256 original ZIP + 25 SHA-pinned required members matched**, and the exact full 521,412,724-byte output stream's SHA-256 was independently recalculated and agreed with the written verifier summary: `d74d92472a8cf3de563d034f65596ec879c98de0d7799529975320c1bf0799dc`. Records: 214,891 available, 147,425 unavailable, 206 monitoring notifications and 45,683 causal forecasts without source-future evaluation labels. Every original eligible prediction matched with numerical tolerance 1e-9. All source-specific expected source-quality labels matched. The verifier independently compares original 10-second source quality labels and each archived available frozen-model result. This work is on current host Python 3.13.5 and the one-SHA decoder; it is **NOT** the Python 3.12 + PyArrow canonical full G5 12/12 or independent scientifically diagnosed EV cooling failure validation.

GitHub Actions currently cannot allocate even a zero-dependency hosted runner (`runner_id=0`, no steps, for Ubuntu 22.04/24.04); CI is separately blocked in [Issue #18](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/18).


## Independent second full stateful replay — scoped G6 reproducibility PASS

A **second newly started** execution from the same exact SHA-256-authenticated
original Thermal ZIP decoded all 90,579 source snapshots and re-ran all four
original frozen-model vehicle streams and source-quality checks. Both runs:

- Completed **362,316 / 362,316** normalized stateful events, 169,208 exact
  archived available reference matches and 36,185 original source-quality
  reference matches.
- Wrote complete files of exactly **521,412,724 bytes** each; neither left a
  partially written final stream.
- Independently verified exactly the same ordered, line-delimited SHA-256:

`d74d92472a8cf3de563d034f65596ec879c98de0d7799529975320c1bf0799dc`

- Independently computed identical *aggregate summary JSON SHA-256*:

`a0086300bab838c0d911526df8903f1d9d3b06812e4823bb27f8aea499affcdb`

Additional local source-only unit tests, including four timestamp precision and
chronology regression tests: **52 / 52 PASS** on Python 3.13.5.

**Scope:** two completed deterministic original **Thermal-only** executions,
not two complete all-five original G5 runs. CI has not started due to
GitHub-hosted runner allocation failure. The canonical 3.12 pinned dependency
G5 and real EV external fault/control validation remain open.

The current upstream PR #14 also already has the narrow pinned-grid fallback
inside its original Thermal stateful verifier; this PR corrects the underlying
decoded source-time precision so that fallback can successfully execute the
full original stateful source rather than failing on the second snapshot.
