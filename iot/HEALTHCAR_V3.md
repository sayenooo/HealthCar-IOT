# HealthCar 3.0

The new vehicle cockpit runs at `/v3/`. The classic driver overview is at `/` and the classic technical workspace is at `/service`. All three use the same loopback-only Python server.

## Windows quick start

Install Python 3.10 or newer. Simulation and gateway mode use the standard library. Node, Docker, MQTT, and original research ZIPs are optional for separate workflows.

```powershell
git clone --branch feat/healthcar-v3 --single-branch https://github.com/sayenooo/HealthCar-IOT.git HealthCar-V3
Set-Location .\HealthCar-V3
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

Open [http://127.0.0.1:8513/v3/](http://127.0.0.1:8513/v3/) if the browser does not open. Stop with Ctrl+C. Use `-Port 8514` if the default port is occupied, `-NoBrowser` for a headless run, or `-Python C:\path\to\python.exe` to choose an interpreter. The equivalent cross-platform command is `python -m iot.v3.launch`.

### Driver view and course demo

Open [Driver view](http://127.0.0.1:8513/v3/drive/) for a plain-language advisory, recent history and charge level when the selected source supplies it. Use the data source menu to switch between the available scenarios or gateway assets.

Open [Course demo](http://127.0.0.1:8513/v3/drive/#demo) and select **Start replay** to review sensor input, the agent decision, MQTT delivery and operator review. The walkthrough summarizes the [recorded manual Paderborn course run](COURSE_MANUAL_2026-11-30.md). It issues no commands, does not publish MQTT messages, and does not require the original database. The record is independent of the selected live or synthetic driver source.

### Presentation walkthrough

1. Open **Vehicle overview** in the Road drive scenario. Coolant temperature and state of charge illustrate configurable advisory rules.
2. Open **Digital twin**, select a hotspot, then open its monitoring page. Change the signal and window, inspect the sample table, and export the selected observations as CSV.
3. Select **DC fast charge** in **Active source** or **Data sources**. Open **Charging** and choose Charging power. The scenarios run on independent synthetic assets and feed the real telemetry ingress every three seconds.
4. Open **Predictions** to see the experimental 30-second horizon and recent error alongside the persistence comparator. Open **AI assistant** for deterministic answers tied to received telemetry and configured rules.
5. In **Advisory history**, use the Resolved filter on Road drive to see the seeded inverter excursion. In **Vehicle settings**, select State of charge and paste the local simulation operator token printed by the launcher to save a different target. Changes apply to advisory evaluation. The temporary simulation database is discarded after a normal shutdown.
6. Open **Original research** to compare held-out results across eight independent historical feeds. The cutaway is a fictional vehicle illustration and is unrelated to the identity of any source asset.

### Gateway-only launch

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1 -Mode gateway
```

Gateway mode starts empty unless the pilot database contains received gateway data. It generates no telemetry and rejects bench and replay messages. The default pilot database is `~/.healthcar/vehicle.sqlite3`. Use `-Database C:\path\to\pilot.sqlite3` to isolate a run. Supply the same private `HEALTHCAR_PILOT_TOKEN` in both the launcher and trusted exporter process environments before starting either process. The token must have at least 24 characters. Keep the server bound to loopback. A generated launcher token is intentionally private when no configured exporter is present.

Use `-Profiles` with a reviewed advisory profile. To enable edits, use `-EnableSettings` and set a separate private `HEALTHCAR_OPERATOR_TOKEN` of at least 24 characters. The browser holds this token only in the form while it is used. The connection panel reports sample reception and freshness and can pause or refresh browser polling. Provision the exporter, credentials and process externally. See [the exporter contract and preflight](VEHICLE_PREFLIGHT.md).

### Run the original research models

The cockpit ships the published held-out evidence. For computed output, use a separate new directory and the existing pinned runtime. From another terminal, after installing `requirements-integration.txt` and `iot/requirements.txt` into that interpreter, run the following with the five verified original ZIPs accessible.

```powershell
python -m iot.product_research_all --packages "C:\path\to\original-zips" --work-dir "C:\path\to\new-research-output"
```

Start the cockpit with `-ResearchDirectory "C:\path\to\new-research-output"` to show worker statuses and recent results. The cockpit reads the dedicated outputs in SQLite read-only mode. The bounded runner makes new inferences on historical inputs and has different evidence scope from a full acceptance replay. See the [audit](HEALTHCAR_V3_AUDIT.md) and [test report](HEALTHCAR_V3_TEST_REPORT.md).
