# G5/G6 saved-replay receipt reattestation (2026-11-14)

## Why this exists

The user-supplied Windows console transcript for the original-source `_009`
replay reports Python 3.12 source preflight, five verified immutable ZIP
archives, **899 passed / 22 skipped** local pytest checks, and two matched
source-separated original five-component runs. It reports
`scoped_g6_reproducibility=true` while explicitly retaining
`g5_full_acceptance=false`, `g6_independent_ev_acceptance=false` and
`independent_physical_ev_fault_validation=false`.

The transcript is evidence of what executed locally, **not** a copy of the
underlying receipt or byte streams. GitHub Actions for PR #30 and PR #31
currently report failure with no job steps visible; do not represent them
as passing CI.

## Recheck saved evidence without rerunning models

This addition is **read-only** and imports the repository's existing
`healthcar.g5_reproducibility.compare` to reopen both run trees, validate
all per-run component, scenario, inventory, code/dependency and original-source
attestations, and recompute SHA-256 of all five JSONL streams in each run.

Run from the verified PR branch on the same Windows machine that has the
previously generated `_009` output directory:

```cmd
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\verify_g5_saved_receipt.py --output-root "%USERPROFILE%\Documents\HealthCar_g5_two_runs_009"
```

A genuine PASS reports `status=verified_scoped_engineering_reproducibility`
and `runs_reverified=2`. Any missing/corrupt/tampered report, provenance
difference, record-count difference, SHA mismatch, false positive acceptance
flag, incomplete run or unsafe top-level directory causes a **nonzero exit**
with `do_not_consume=true`.

Additional safety gate: the receipt verifier rejects missing directories and
symbolic links at each top-level run, `component_run` and `runtime_report`
boundary before invoking the canonical byte comparator.

**Isolated source-only smoke validation (audit host, Python 3.13.5):**
the **exact GitHub blob** of `scripts/verify_g5_saved_receipt.py` was
reconstructed locally and its Git blob SHA matched
`f35c507fa1cae15423be00c10bae5f14bf93d770`; **8/8 focused smoke
cases passed** with a stubbed `healthcar.g5_reproducibility` import
and a fake comparator. This confirms only the script's local acceptance,
rejection and symlink guards. It is **not** a test of the original five
datasets, canonical SHA verifier, repository's full pytest suite or
Python 3.12 Windows runtime. GitHub Actions remain blocked at runner allocation.

The report deliberately omits original ZIP paths, individual source rows,
model bytes, detailed source identifiers and five private stream hashes.
Nothing is uploaded, rewritten or inferred from an absent file. Unit tests
use a fake comparator only to test the receipt gate; they do **not** substitute
for the real byte-level replay verifier.

## Approval boundaries

**Passed when actually attested**: two complete, independently saved five-source engineering replays;
source identity, saved stream bytes, counts, model/code/
dependency provenance consistent across the two saved runs.

**Still open**: broad G5 integration/full acceptance, independent external
physical EV fault/service-label validation and full G6 EV acceptance.
Temperature and charging session predictions are not actual vehicle-fault
certifications. PR #30 remains Draft until both the saved raw evidence and
branch/CI checks have been independently reviewed.

Do not commit original ZIPs, telemetry, trained model binaries, or generated
JSONL streams to this repository.
