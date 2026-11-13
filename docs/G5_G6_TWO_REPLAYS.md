# G5/G6: two complete original-source verification runs

This branch adds a single command that checks the immutable provenance of **all
five private original research ZIPs**, runs the complete canonical 12-step G5
scenario **twice** in separate output directories, and compares the exact five
normalized JSONL streams and required code/Python/package/source hashes.

## Environment (required, no overrides)

Use **Python 3.12** in a clean virtual environment and install the pinned
`requirements-integration.txt` exactly. Place the five original ZIPs in one
PRIVATE local directory. Never commit or upload the research archives.

```bash
python -m pip install -r requirements-integration.txt
python scripts/run_g5_two_replays.py \
  --packages-dir "/private/original_five_zip_archives" \
  --output-root "/private/brand_new_g5_two_runs" \
  --timeout 1800
```

On Windows use `py -3.12 -m venv .venv` and then the environment's
`.venv/Scripts/python.exe` for the commands above. On Unix use
`python3.12 -m venv .venv`. The two-run output directory must **not** exist
before launch and must be outside the source and repository directories.

Exit meanings:
- **2 / blocked**: wrong/missing original ZIPs or incompatible Python/package
  versions; models are not run and no output directory is created.
- **1 / failed**: an incomplete G5 run, stream inventory failure, comparison
  mismatch or other failure; preserve local logs for diagnosis, do not count
  this as reproducibility.
- **0 / matched**: both original full source-bound verification runs completed
  and their five streams, record counts and source/code/runtime provenance match.

The job does not fit new models or access live vehicles. A `matched` outcome is
**engineering replay only**; independent actual EV fault/capacity validation,
cross-component live routing, field deployment, physical failure probabilities,
and full product G5/G6 acceptance remain separate work.

Scope includes Battery, Motor, Inverter, Thermal and Charging **as distinct
original physical sources**, never as one fictitious EV. Exact runtime stream
attestations are mandatory before second-run comparison.
