# HealthCar-IOT — course extension architecture

```mermaid
flowchart TD
  S["8 historical feeds: 5 domains"] --> P["Virtual sensor adapters"]
  P --> B["Local Mosquitto MQTT"]
  B --> V["Validated subscriber / SQLite"]
  V --> M["Frozen source-specific model inference"]
  M --> A["Contextual advisory agent / 5-result window"]
  A --> D[("Committed inference + evidence")]
  D --> U["Research dashboard"]
  D --> T["Course sender / tool adapter"]
  T --> E["MQTT event + decision"]
  T --> G{"Action risk"}
  G -->|LOW or MEDIUM| L["MQTT advisory action"]
  G -->|HIGH| H["MQTT approval request"]
  E --> R["Course receiver"]
  L --> R
  H --> R
  R --> Q[("Durable receipts + approval state")]
  R -->|Application ACK| T
  Q --> O["Local operator console"]
  O -->|Reject| Q
  O -->|Approve + dispatch| X["MQTT simulated approved action"]
  X --> R
  R -->|Execution receipt + ACK| O
```

The original seven-layer architecture is retained. The course sender is an opt-in sidecar; it does not change frozen models or the historical acceptance databases. The broker can be configured, but official classroom compatibility is unverified. No physical actuation. A [bounded simultaneous archive-backed rehearsal](../iot/COURSE_ACCEPTANCE_2026-11-30.md) and [manual operator rehearsal](../iot/COURSE_MANUAL_2026-11-30.md) passed.
