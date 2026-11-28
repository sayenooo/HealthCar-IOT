# M07 full acceptance runner

The six-feed acceptance runner requires the exact five registered archive filenames in one local directory. It verifies ZIP SHA-256, required Python imports, clean tracked Git revision and broker TCP connectivity. TCP alone is not MQTT delivery evidence; each source gate actually uses the broker.

PowerShell from the repository root, after installing iot/requirements.txt and requirements-integration.txt in a compatible environment:

    $env:PYTHONPATH = "$PWD\\src;$PWD"
    docker compose -f iot/compose.yaml up -d
    python -m iot.run_acceptance --packages "C:/path/to/original-zips" --work-dir validation-preflight --preflight-only
    python -m iot.run_acceptance --packages "C:/path/to/original-zips" --work-dir validation-all

Use a new output directory each time. The runner records a revision, preflight, per-source log, and acceptance.json, with a nonzero exit code on failure. A preflight-only report never claims system PASS. The full run can be resource-intensive; it is deliberately local to avoid publishing the archives. The six feeds do not include NASA SOH or charging session risk. Visual browser acceptance remains separate. The local assistant environment has all five archive SHA pins verified but lacks paho-mqtt, PyArrow, Streamlit and Mosquitto; full archive MQTT gates have not been executed there.
