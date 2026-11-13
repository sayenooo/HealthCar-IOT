## Canonical fail-closed launch (G5 original archive research)

The safe one-command entrypoint first verifies **all five original ZIP SHA-256
values**, exact scientific package versions and Python 3.11/3.12, before
allocating an output folder or invoking any frozen model.

```bash
python scripts/run_g5_canonical.py \\
  --manifest examples/g5_offline/scenario.json \\
  --packages-dir /private/original_healthcar_zips \\
  --output-dir /private/brand_new_run \\
  --timeout 1800
```

- `blocked` / exit 2: environment or source attestation fails, no model invocation
  and no output directory. Fix issues rather than installing unapproved versions.
- `failed` / exit 1: an actual original-source attempt was made, but required
  runner and inventory evidence did not pass. Local output is diagnostics only.
- `passed` / exit 0: both the full source-bound original verifier and strict
  five-runtime source-aware inventory report pass. It is an **offline research
  reproducibility** claim only, not G5 full general new-input acceptance or
  independent vehicle diagnosis.

No driver-facing physical failure risk, whole-vehicle health score, or
production deployment is claimed by any exit code.
