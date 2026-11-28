# Full Windows acceptance — 2026-11-28

User-supplied PowerShell final report, revision 6f150930cdbabbe4fdfa15413a7f92be010a53cc. Started 06:31:15 UTC, finished 11:26:03 UTC (4 h 54 min 48 s). All eight gates passed at absolute numerical tolerance 1e-9 with restart parity; five archive SHA-256 checks and ten dependency checks passed. This records the supplied execution report, not a separate execution in CI.

| Source | Input events | Outputs | Available | Reference matches | Notifications |
|---|---:|---:|---:|---:|---:|
| BMW | 555 | 555 | 547 | 555 | 6 |
| NASA | 636 | 1908 | 1848 | 1848 | 0 |
| Paderborn | 952 | 952 | 952 | 952 | 80 |
| PRONOSTIA | 7532 | 7532 | 7497 | 7497 | 0 |
| IGBT | 622 | 1244 | 1196 | 1244 | 16 |
| Thermal | 90579 | 362316 | 214891 | 169208 | 206 |
| Charging current | 202244 | 404488 | 401693 | 401693 | 235 |
| Charging session risk | 596913 | 155841 | 155841 | 155841 | 14785 |
| Total | 900033 | 934836 | 784465 | 738838 | 15328 |

150371 unavailable results and 45683 additional causal Thermal forecasts are retained with original semantics. Reference counts include some archived unavailable outputs. These are software reproduction/coverage counts, not model accuracy or physical-vehicle validation. An attempted second launch failed safely because the output directory already existed; the successful report was not overwritten.

## M07.5 — unified dashboard browser acceptance

Preserve the original validation-full-v1 directory. The dashboard now opens all eight databases in read-only mode, checks per-run input/result counts against the completed acceptance ledger, and routes selections to the original source database. No database merge, archive extraction, re-inference or MQTT broker is necessary for viewing this static evidence. Overview availability and notification totals use the completed report; open signal episodes and detail rows are queried from the databases. This is not a cryptographic re-verification of every database row.

PowerShell from repo root:

    $env:PYTHONPATH = "$PWD\src;$PWD"
    $env:HEALTHCAR_IOT_ACCEPTANCE_DIR = "$PWD\validation-full-v1"
    .\.venv-iot\Scripts\python.exe -m streamlit run iot/dashboard.py --server.address 127.0.0.1

Open http://127.0.0.1:8501. Expected totals: 900033 measurements/events, 934836 results, 15328 notifications. Visit all five component tabs; choose source/stream and task/horizon, inspect chart or classification, agent decisions, evidence history and JSON export. In Charging, also select a session_risk stream. Representative browser checks subsequently passed; see DASHBOARD_V3.md. Exhaustive UI permutations and formal performance benchmarking are not claimed. Return to normal live/replay single-database mode using Remove-Item Env:HEALTHCAR_IOT_ACCEPTANCE_DIR.
