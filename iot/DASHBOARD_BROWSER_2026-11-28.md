# Dashboard browser evidence — 2026-11-28

User screenshots on revision 9950c4c show the acceptance collection loading on Windows and navigation to Battery, Motor, Inverter, Thermal and Charging (session risk). Aggregate metrics: 900033 measurements, 934836 model results, 15328 notifications, 270 open signal episodes. Component output counts: 2463, 8484, 1244, 362316, 560329. Telemetry and model plots rendered for all five components. The screenshots did not exercise every source/task/horizon, agent history or export; those checks remain open.

CI on 9950c4c: IoT smoke and research integrity passed on push and PR (46140315917, 46140315903, 46140312540, 46140312564).

Follow-up presentation changes: show advisory before plots; put sensor details behind an expander; select relevant measured channels rather than capture indices or fixed force by default; focus plot axes on the visible record window; show probability in percent, with fixed 0–100 scale; clarify that future observation not provided is distinct from model abstention. No model, database or acceptance ledger changes. New browser check and CI required.
