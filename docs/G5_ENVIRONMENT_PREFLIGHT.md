# G5 canonical environment + original ZIP preflight

Before attempting a potentially long five-source G5 run, check whether this
machine has the **exact** expected research integration environment and all five
immutable original package bytes:

```bash
python scripts/preflight_g5_environment.py \\
  --packages-dir /private/original_healthcar_zips \\
  --report /private/new_g5_preflight.json
```

Exit 0 / `status=ready`: five ZIP SHA-256 values match the frozen repository
registry, no source ZIP is a symlink, Python is 3.11/3.12, and the seven
necessary distribution versions exactly match `requirements-integration.txt`.
This allows the **attempt** of the expensive original-source run; it does not
mean any model was executed successfully.

Exit 2 / `status=blocked`: fix the reported missing / mismatched dependencies
or source archives **before** creating a new G5 scenario directory.

Do not publish the original source ZIPs, raw telemetry or per-asset model data.
The report intentionally contains no source file paths, sensor values or VINs.

A successful preflight is **not** a G5 12/12 PASS, G6 robustness acceptance,
new independent dataset evaluation, or true EV fault validation.

After a successful preflight:

```bash
python scripts/run_g5_offline_scenario.py \\
  --manifest examples/g5_offline/scenario.json \\
  --packages-dir /private/original_healthcar_zips \\
  --output-dir /private/new_g5_run \\
  --timeout 1800
```

For scientific acceptance follow the independent real-EV evidence gates.
