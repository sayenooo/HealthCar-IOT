# Three-minute non-technical demo — rehearsal script

**Preparation:** start the research dashboard and the course receiver/operator console for an isolated fresh run. The bounded simultaneous sensor, inference and course sender path passed on 30 November; use a fresh run for the presentation and confirm it succeeds. The old bounded acceptance script runs sensor replay and inference sequentially, so forwarding its completed results is not a simultaneous live demo. Do not replace the original validation directory. Keep an offline fallback labeled recorded evidence.

| Time | Show | Say |
|---|---|---|
| 0:00–0:25 | Dashboard and five domains | Imagine an EV engineer reviewing several streams of measurements. HealthCar helps identify unusual behavior and decide what to inspect. |
| 0:25–0:50 | Virtual sensor and MQTT | Historical measurements act as virtual sensors. They travel through a real message broker into task-specific predictive models. |
| 0:50–1:25 | Fresh Paderborn replay and inference evidence | Here a laboratory bearing record arrives, the model evaluates its condition, and our agent uses evidence and recent history to choose a recommendation. |
| 1:25–2:05 | MQTT event, decision, action and ACK; operator console | A warning is delivered immediately. A simulated maintenance ticket needs a human decision. I can approve one and reject another; only the approved request can be dispatched and acknowledged. |
| 2:05–2:35 | Evaluation table | Thermal prediction at 120 seconds reduced MAE by 34.1%. Charging code prediction achieved ROC-AUC 0.804, with 5.24% false positive rate and 42.28% recall. We report missed cases and weak models too. |
| 2:35–3:00 | Architecture, limitations and closing | This is a research prototype, not vehicle control or a confirmed failure diagnostic. Its contribution is a traceable IoT-to-AI-to-action workflow with human oversight. |

If live run is not successful, show the previous verified research dashboard and fixture-based course tests, clearly label each, and report the failure instead of claiming PASS.

Before recording: confirm fresh source archive availability, actual run ID, receiver acknowledgements, approve/reject evidence, and instructor contract. The local browser approval rehearsal passed separately. The 3-minute schedule is a rehearsal target, not an achieved timing result.
