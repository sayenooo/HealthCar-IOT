# G5 original Thermal PyArrow vs pinned-decoder clock parity — 2026-11-13

## Detected canonical-run blocker

The original source-verified Thermal stateful verifier loads the exact same
`thermal_grid_10s.parquet` through one of **two different reader paths**:

1. In the canonical environment with the required `pyarrow==26.0.0`, the
   verifier uses `pd.read_parquet()`.
2. When PyArrow is missing, it falls back to
   `read_pinned_thermal_grid.decode_pinned_grid()`. That decoder was already
   repaired to restore the original `ambient_source_time` precision.

Before this change only path 2 restored the original source clock. As a
result the canonical G5 environment (which **requires** PyArrow!) could
still produce the same false stale/future sensor classification that earlier
blocked the original full Thermal replay.

## Code change

The original Thermal verifier now invokes one shared
`load_original_verified_grid(path)` loader on either path. Immediately
after decoding it restores **only** the single original
`ambient_source_time` column with the previously verified
`original_source_timestamp` microsecond conversion. No model data,
sensor measurements, target values, source/session IDs, forecasts, alert
thresholds, feature definitions or other timestamps are altered.

`verify_package()` still verifies all original archived source/model member
SHA-256 checksums **before this loader is called**. The custom fallback
continues to enforce the original Parquet member SHA.

## Fresh original data evidence

From the **unmodified private original Thermal ZIP**, independently checked
the original grid member SHA-256
`a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe`.

- **90,579** original 10-second source rows, **18** original columns
- **90,577** non-null original ambient source clocks
- **67,612** timestamps differ at sub-microsecond nanosecond resolution
  between unrounded raw source and the precision-restored reference
- Restoring the ambient clock from a *raw unrounded native-timestamp
  DataFrame* resulted in an **exact** `pandas.testing.assert_frame_equal(...,
  check_exact=True)` against the earlier source-pinned fallback data:
  **90,579 / 90,579 rows × 18 / 18 columns identical**
- This is a true full-original-source **input/reader equivalence**
  experiment, *not* a test run with PyArrow installed; the current
  execution host still lacks the PyArrow package and Python 3.12.
- Four new reader-path/quality regression tests; targeted local G5 tests:
  **19/19 PASS** under Python 3.13.5, including canonical and 2-replay
  launcher logic. The full original Thermal two-run stateful replay
  previously passed on the repaired source-specific decoder; the exact
  reader parity now connects the canonical PyArrow path to those
  source-bound inputs.

## Acceptance boundary

The full canonical five-source 12-step G5 integration has **NOT** been run
successfully in the specified Python 3.12 pinned dependency environment.
GitHub-hosted Actions remains blocked before runner allocation
(`runner_id=0`, no executed steps). This repair is an independently
verified **source input equivalence and G5 reliability improvement**, not
scientific confirmation of diagnosed EV thermal failures or end-to-end G6
acceptance.
