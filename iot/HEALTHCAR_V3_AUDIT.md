# HealthCar 3.0 repository audit

Baseline `95e02407c27950dd91c73ce4c35fce3b0054d04a` on `feat/healthcar-product`. This review covers repository source, published evidence, ingress, live pilot, course transport, and user-facing surfaces. Archive-backed runs have separate data and execution requirements.

## Architecture and integration

| Surface | Implemented upstream behavior | HealthCar 3.0 integration |
|---|---|---|
| Product vehicle pilot | Loopback stdlib HTTP, selective channel schema, broad value checks, source clocks, monotonic sequence and idempotent exact retries. SQLite stores normalized frames and local settings. | The new frontend is served under `/v3/` on the same origin. Legacy `/` and `/service` remain available. |
| Raw gateway | Existing `product_gateway` maps configured JSONL measurements into normalized engineering units and authenticates writes. Missing measurements are omitted. The gateway does not buffer failed requests. | Uses unchanged ingress. Gateway-only launch takes optional reviewed profiles and an isolated persistent pilot path. Exporter identity is an assertion; please verify source coverage before use. |
| Product advisory policy | Per-asset thresholds and minimum charge preferences apply only to fresh normalized telemetry. Temperature trend and actual values may generate advisories. | The dashboard shows current open episodes and observed values. An advisory is a configured rule outcome. |
| Product notification history | Records transactional episodes for bench/gateway signals, updates while open, and resolves only with eligible fresh evidence. Up to 200 records across all assets, open first. | Filter the selected source’s episodes by lifecycle and component. Inspect opening and latest evidence. No push, email, or acknowledgement API exists here. |
| Product agent | Deterministic contextual explanations include recent contiguous change, active rules, data freshness, and eligible shadow evidence. | Specific prompts display API-provided context. No free-form LLM, remote inference, vehicle command or repair dispatch. |
| Product predictions | 30-second ordinary least-squares temperature trend. Online direct ridge in shadow mode compares recent chronological errors against persistence, and withholds estimates unless quality and history gates pass. | Shows trend and model outputs separately, alongside rolling error and availability. Paused, stale or unavailable readings have explicit status. |
| Product settings | Opt-in operator credential, separate from ingress. Stores revision records for existing normalized assets. No API for deleting a rule or changing physical settings. | Edits supported thresholds. Browser polling settings and theme are local to the UI. Gateway mode is selected at launch. |
| Course transport | Schema-scoped MQTT virtual source and inference path; separate event, decision, action, approval, and ACK stages for the course loop. Includes a simulated ticket receiver and a human-approval path. | Read the [course contract](COURSE_CONTRACT.md) and [recorded course acceptance](COURSE_ACCEPTANCE_2026-11-30.md). 3.0 does not send course actions or require a broker. |
| Research execution | Source adapters, pinned archives, causal features, task-specific model artifacts, deterministic research agent, and dedicated inference databases. Streamlit can federate completed runs read-only. | The Original research view shows checked-in held-out metrics and optional read-only status and output from the existing bounded launcher. No research DB writes from 3.0. |
| Prior web surfaces | The classic product has a driver overview and service workspace with telemetry/predictions/settings/history. Health Web and Demo Web expose recorded academic component and approval demos. The Streamlit dashboard provides research charts, agent evidence and JSON export. | The 3.0 frontend is independent of their markup and state. All prior entry points remain in the repository. |

### Product HTTP contract

| Method and path | Consumer / output |
|---|---|
| `GET /api/state` | Source discovery, freshness, up to 60 history samples per signal, rule/agent context, trend, shadow evidence and settings catalog |
| `GET /api/notifications` | Persisted advisory episodes with opening and latest evidence; filtered locally by the cockpit |
| `GET /api/research` | Optional bounded runner source status, counts, recent results and flags from read-only research databases |
| `POST /api/settings` | Separate operator token, recognized local origin, real source and supported channel rules |
| `POST /api/telemetry` | Authenticated local ingress called by the simulation or external adapter, never by the browser |

## Datasets and model scope

| Independent historical source | Target and evaluation boundary |
|---|---|
| BMW i3 road trips | Pack voltage monitoring, eight trip holdouts; no confirmed fault labels. Separate power-residual novelty research uses quantized windows. |
| NASA Li-ion cells | Relative capacity-derived SOH at +1/+5/+10 recorded cycles; four held-out lab cells. Never transferred to the pilot vehicle. |
| Paderborn | Bearing-condition classification on held-out physical bearings. Runtime fusion and alternative vibration-only scores are distinct. |
| PRONOSTIA | +300 s laboratory vibration RMS indicator on held-out bearings. The simple baseline performed better on reported MAE. |
| NASA IGBT | On-state voltage and +60 s indicator on four held-out devices. Persistence was selected for the forecast folds. |
| TUM CUPRA Born | Coolant inlet temperature monitoring and +30/+60/+120 s forecasts across four held-out vehicles. |
| Controlled charging current grid | +0.1 s current expectation, four group-disjoint folds over 238 recordings. |
| Historical public charging sessions | 30-minute technical termination-code target, chronological test on previously seen charging stations. |
| CALCE CS2 | Separate curated battery cross-laboratory evaluation; published summaries are available under the research checkpoint. No CALCE feed in the product runtime registry. |

The [held-out evaluation](COURSE_EVALUATION.md) is the source for displayed model metrics. [Source lineage](../docs/DATA_PROVENANCE.md), [scientific limitations](../docs/RESEARCH_LIMITATIONS.md), and the [source registry](../components/research_packages.json) document data cuts and missing original inputs. Local files include curated derived measurements, source manifests, reports and reference fixtures. Bulk raw inputs and local database contents are deliberately absent from Git. Full historical parity was recorded upstream at a different revision. The cockpit’s synthetic sample counts, configuration warnings and rolling errors do not establish physical fault performance.

## Deliberate product decisions

- The twin is a fixed, photorealistic cutaway with five interactive hotspots. It illustrates subsystem locations and reflects selected-source measurements. It is not a geometric reconstruction or a physical connection.
- Road drive and DC fast charge use independent synthetic streams with identifiable labels. They exercise the same authenticated ingress and policy paths as normalized data. Pause freezes browser updates while server ingestion continues.
- The five system monitors choose an actual channel per source and show the last value, not a calculated health score. CSV records explicitly identify bench/gateway/replay and elapsed/Unix clock semantics.
- Historical validation and freshly computed bounded historical output are distinct from product forecasts. No overall model accuracy, calibrated physical failure probability, health score, or remaining useful life is published by the cockpit.
