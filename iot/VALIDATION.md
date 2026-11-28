# M03.1 — original archive model acceptance

The default hosted IoT CI is source-only and cannot access private original archives. This separate gate requires an actual local Mosquitto broker and the pinned original ZIPs, with the original integration dependencies installed (Python 3.12 recommended). It starts its own subscriber and uses fresh SQLite work directories. Do not run another subscriber writing to those databases.

From repository root, start the broker (docker compose -f iot/compose.yaml up -d), then in PowerShell:

    $env:PYTHONPATH = "$PWD\\src;$PWD"
    python -m iot.validate_inference --source bmw --archive "C:/path/Battery.zip" --work-dir iot-validation-bmw
    python -m iot.validate_inference --source igbt --archive "C:/path/Inverter.zip" --work-dir iot-validation-igbt

Each command checks actual MQTT delivery, full source measurement count, frozen-model execution, normalized result parity (absolute tolerance 1e-9, exact metadata and flags), every original notification and duplicate-free restart. A successful run writes summary.json; failure produces no passing summary. Logs and database remain for diagnosis.

Expected full-source inventories: BMW 555 inputs / 555 results / 6 notifications; IGBT 622 inputs / 1244 results / 16 notifications. These are acceptance targets, not evidence of an executed IoT gate.

Separate local archive-only check on 2026-11-28 (Python 3.13.5, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, joblib 1.5.3): both original ZIP SHA-256 pins matched, original archived StreamMonitor and InverterAdapter were actually executed using historical feature tables. BMW matched 555 reference statuses/flags and available numerical values (547 available, 6 notifications); IGBT matched all 1244 legacy event records (1196 available, 16 notifications). This check did not execute the GitHub IoT worker or a real broker, and is not a replacement for the gate above. Local environment lacks paho-mqtt and Mosquitto.

Motor, Thermal, Charging, NASA SOH and session risk have separate outstanding gates. No whole-vehicle failure validation is implied.
