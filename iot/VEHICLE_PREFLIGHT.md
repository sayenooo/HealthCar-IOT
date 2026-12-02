# HealthCar physical vehicle pilot — offline preflight

The product is an advisory research prototype. No vehicle connection, safety clearance, physical fault prediction or compatibility with any particular vehicle is established by this check.

## Run locally (no server, credentials or hardware required)

From the product checkout on Windows:

```powershell
$Python = Join-Path $HOME "Documents/HealthCar-IOT/.venv-iot/Scripts/python.exe"
& $Python -m unittest discover -s iot/tests -p test_product_vehicle_preflight.py -v
& $Python -m iot.product_vehicle_preflight --demo
```

The demo is synthetic and marked bench. The report covers mapped and observed channels, missing records, source time, sampling gaps, and offline experimental regression evidence. Its pass means only that the input contract was accepted. Missing channels and unavailable forecasts are explicitly reported and do not mean healthy.

## Prepare a real export

Choose a specific EV make, model, model year and authorized manufacturer API or telemetry exporter. Verify signal definitions, units, conversion, timestamps, sampling cadence and access permissions against documentation. Do not guess CAN IDs, diagnostic PIDs or operating limits. Use an authorized, read-only exporter; no vehicle bus commands are issued by this project. Collect data while safely parked or using a qualified supervised test arrangement. Remove VIN, location and other unnecessary identifiers from the export.

The mapping schema is illustrated by [product_gateway_bench.json](product_gateway_bench.json), which is a synthetic example, not a real vehicle configuration. A separately verified mapping must use a unique local asset alias and gateway mode. Export JSONL records with seq, timestamp (UTC Unix seconds), and measurements (each with value and unit).

```powershell
& $Python -m iot.product_vehicle_preflight --mapping "C:/path/to/verified-mapping.json" --input "C:/path/to/authorized-export.jsonl"
```

Review observed coverage per component before enabling any configured advisory. An offline regression result is evaluated at the final recorded origin and is not a live forecast. The report never transmits packets or writes databases.

Next gates: independently verify exporter identity and signal semantics, run isolated gateway-only ingestion with new credentials, measure missingness and latency, validate predictive performance with real held-out measurements and appropriate labels, and verify advisory behavior. The original frozen research models remain separate until their input contracts and external validity are established. Do not use the website while driving or as a substitute for manufacturer warnings or qualified service.
