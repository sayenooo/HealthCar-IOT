# G5 Thermal: immutable-model inference performance checkpoint (2026-11-13)

## Scope
An **engineering optimization only** of the frozen TUM CUPRA Born Thermal
original-source causal streaming runtime, without retraining, adjusting any
threshold, redefining a task, adding future information, or changing the source
package. Same chronological input, observations, empirical bands and results.

## Why this matters
A prior full original-source G5 run had timed out at Thermal after 355,779 of
362,316 result events with a 900-second per-stage limit. Increasing the limit to
1,800 seconds without profiling did not itself demonstrate success.

Local profiling with the original **CUP2** four horizon models, 400 synthetic
valid 10-second snapshots at an original historical segment clock, located
most time in `sklearn.ensemble.RandomForestRegressor.predict()` running one
small vector through a per-tree joblib dispatch, repeated four times per source
snapshot.

## Change and validation
The original frozen random forests use `n_jobs=1`. On **exact** sklearn
`RandomForestRegressor` instances with `n_jobs=1`, a one-row numeric feature
matrix is first verified as finite, converted to `float32` like
`forest.predict`, and then each original fitted tree is evaluated in
estimator order. Predictions are accumulated in `float64` then divided by
the original number of trees. Non-forest and non-single-thread models retain
the original `predict` call. No changes to state, error rollback, model
fitting, input feature ordering or alert logic.

**Real frozen model parity**: 490 comparisons across **all 14 original
CUPRA RandomForestRegressor model bundles** showed **zero non-identical
floating-point predictions** (max absolute difference exactly 0).

**Original session-level causal API comparison**: 350 valid synthetic 10-second
snapshots aligned with actual `CUP2_00343` session timestamps, using the real
original four frozen model bundles. Compared 1,400 normalized output events,
one for monitoring and three for future horizons per snapshot, with the same
ordering and canonical JSON bytes. **SHA-256 before and after identical**:

`69befe2f2df487534b19e96a8d7b2b3da5665269f40da92369dc12979302467a`

Wall time for this small local, single-process reproducible control exercise:
original **5.2345 s**, fast path **1.4385 s** (approximately **3.64×** faster).
CPU/machine-dependent; not an EV inference-latency benchmark. Synthetic
snapshots use valid signal values but are NOT any new measured vehicle traces.

**Regression tests**: 5 standalone tests on a deterministic fitted synthetic
forest, invalid features, model non-mutation, non-forest dispatch and
multi-thread fallback; tested locally together with 15 launcher tests:
**20/20 PASS** on Python 3.13.5 and scikit-learn 1.8.0.

## Acceptance limits
- This **does not** validate a new original Thermal ZIP replay of all 90,579
  archived 10-second snapshots. A successful future full stream must still
  compare to archived original results with numerical tolerance 1e-9 and pass
  strict 5-stream SHA/count inventory. Original ZIP sha remains immutable.
- Python 3.12 and pinned `pyarrow` / `xlrd` are still required to execute
  the complete original 12-step G5 scenario in the canonical environment.
- There are no independent diagnosed EV cooling-fault labels, accepted live
  sensor latency or physical failure probabilities.

The speedup reduces the **likely** Thermal bottleneck, but the **full**
original-archive 12/12 must be measured rather than estimated from this sample.

## Four physical source vehicles: independent end-to-end serialization checks

Performed four additional source-session-clock exercises with the original
**immutable frozen models** and 180 chronological valid synthetic as-of
snapshots per real historical session. Original and optimized runtime events
were compared **byte-for-byte** after canonical JSON serialization (720 output
events per vehicle, including the initial unavailable/warmup stages):

| Original vehicle | Session | Events | Old time (s) | Optimized time (s) | SHA comparison |
|---|---|---:|---:|---:|---|
| CUP2 | CUP2_00343 | 720 | 2.771 | 0.730 | Identical |
| CUP3 | CUP3_00028 | 720 | 2.867 | 0.773 | Identical |
| CUP4 | CUP4_00551 | 720 | 2.124 | 0.585 | Identical |
| CUP5 | CUP5_00345 | 720 | 2.036 | 0.557 | Identical |

Combined **2,880/2,880 events byte-identical** in these replay exercises.
The exercises do not independently validate actual measured vehicle traces,
physical fault labels or performance across all 90,579 archived snapshots.

No official full G5 12/12 acceptance is claimed until the complete canonical
source execution is rerun with the required pinned environment.
