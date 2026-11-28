# HealthCar-IOT — implemented system architecture

M08 architecture baseline. Full historical-data integration acceptance on 6f15093; dashboard v3 CI and representative Windows browser acceptance on 0eef69b. The architecture depicts implemented software, not a proposed sensor installation. Five domains use separate research assets; no synchronized physical EV, vehicle control, or validated physical-failure probability.

```mermaid
flowchart TB
  subgraph L1["1 · Virtual sensor layer / historical data"]
    B["Battery: BMW / NASA"]
    M["Motor: Paderborn / PRONOSTIA"]
    I["Inverter: NASA IGBT"]
    T["Thermal: TUM CUPRA Born"]
    C["Charging: controlled recordings / session events"]
  end
  subgraph L2["2 · IoT communication"]
    P["Source adapters / measurement envelopes"]
    Q["Local Mosquitto · MQTT QoS 1"]
    S["Subscriber"]
    P --> Q --> S
  end
  B --> P
  M --> P
  I --> P
  T --> P
  C --> P
  subgraph L3["3 · Validation and data processing"]
    V["Schema, topic, identity, sequence, source clock"]
    D[("SQLite measurement store")]
    F["Exact source-row verification / causal features and history"]
    V --> D --> F
  end
  S --> V
  subgraph L4["4 · ML inference"]
    HM["A · Health monitoring / current assessment"]
    PM["B · Predictive maintenance / future indicators"]
    R["Normalized results / availability / model flags"]
    HM --> R
    PM --> R
  end
  F --> HM
  F --> PM
  A[("Verified research archives / model artifacts")] --> F
  A --> HM
  A --> PM
  subgraph L5["5 · Contextual advisory agent"]
    O["Observe"]
    N["Analyze · recent 5 results"]
    E["Decide"]
    X["Act · advisory only"]
    Y["Reassess on next valid result"]
    O --> N --> E --> X --> Y
    Y --> O
  end
  R --> O
  subgraph L6["6 · Decision and evidence persistence"]
    W["Warning / review / continue / request observations"]
    H["Signal lifecycle"]
    J[("SQLite inference, agent decisions and advisory history")]
    W --> H --> J
    W --> J
  end
  X --> W
  R --> J
  J -. "prior scoped evidence" .-> N
  subgraph L7["7 · Unified Streamlit dashboard"]
    U["Overview / Monitoring / AI Agent / History"]
    K["Charts, recommendations, source evidence, JSON export"]
    U --> K
  end
  J --> U
  D --> U
  K --> USER["Research user / driver-facing advisory concept"]
```

## Tasks and source boundaries

| Domain | Task A — current assessment | Task B — future indicator |
|---|---|---|
| Battery | BMW pack-voltage monitoring | NASA laboratory relative-capacity SOH, 1/5/10 recorded cycles |
| Motor | Paderborn laboratory bearing classification | PRONOSTIA vibration RMS indicator, 300 s |
| Inverter | Laboratory IGBT Vce monitoring | Vce indicator, 60 s |
| Thermal | Coolant inlet temperature monitoring | Coolant inlet temperature forecast, 30/60/120 s |
| Charging | Controlled current response monitoring | Current response expectation, 0.1 s; reported technical session termination risk, 30 min |

11 distinct task identifiers; multiple horizons are separate result records. Charging session probability is an event-specific technical termination-code probability, not physical component failure. NASA uses original reconstructed fitting parameters; other paths load pinned model artifacts. Original prepared measurement/feature records are replayed; the software does not claim real-time raw sensor waveform acquisition. MQTT transport precedes durable measurement ingestion; new inference runs from accepted measurements, not saved estimates. The archived-results replay mode is separate and omitted from the main fresh-inference diagram.

## Implementation mapping

| Layer | Source |
|---|---|
| Virtual sources | sensors.py, grid_sensors.py, session_sensors.py, packages.py |
| Communication | compose.yaml, mosquitto.conf, subscriber.py, sensors.py |
| Data processing | measurement_store.py, inference.py (index_source, accept), original component runtimes |
| ML | inference.py (FrozenModels), nasa_soh.py, session_calendar.py, original component scripts |
| Agent | agent.py (contextual-agent-v2, window 5) |
| Lifecycle / persistence | actions.py, inference.py, core.py |
| UI | dashboard.py, dashboard_bundle.py, dashboard_data.py |

The full acceptance runner exercised the eight sources sequentially through real local MQTT, then inference and restart verification. The dashboard federates eight completed SQLite databases read-only. It does not need the broker running to inspect historical results. The agent is deterministic and contextual; it is not an LLM, autonomous repair controller or notification delivery service.

## Validation evidence

900033 input events, 934836 model results, 738838 reference matches at absolute tolerance 1e-9, 15328 model notification flags, 8/8 restart parity. 784465 available, 150371 unavailable; 45683 additional causal thermal forecasts are not reference matches. These are coverage and reproducibility statistics, not accuracy. Full report and dashboard evidence: FULL_ACCEPTANCE_2026-11-28.md and DASHBOARD_V3.md.

Scientific limitations: original task-specific model performance still applies; motor forecast did not outperform its baseline. Independent physical failure validation, production security, live sensors, vehicle-level diagnosis and the original research project's open physical G5 gates are outside this software acceptance.
