# UNSENT — research request for de-identified session-level EV measurements

**Draft only, prepared 13 November 2026. Not sent to the authors, and no data access or permission has been granted.**

**To:** corresponding author of the public *Battery health reporting fails independent validation across manufacturers* study (contact details to be confirmed from the publisher's current paper or repository; **do not invent an email address**).

**Subject:** Academic request: de-identified EV charging sessions, sensor definitions and battery reference-capacity evidence

Dear authors,

I am working on HealthCar, a non-commercial academic project examining whether battery-health indicators derived from electric-vehicle measurements generalize to vehicles outside a model's training data.

Thank you for openly releasing the `battery_epidemiology_anonymized.csv` dataset with 1,114 vehicle-level summaries and the accompanying reproducibility code. We verified the published data revision and reproduced a separate within-platform cross-sectional baseline on `dq_median`. We did **not** treat this partial charge-window metric as independently measured full-pack SOH.

Your repository states that de-identified session-level data may be available from the corresponding author upon reasonable request. Could you advise whether an approved research-access option exists for a **small, bounded set of de-identified charge sessions** from genuinely separate vehicles, with:

1. **Input contract and sampling:** monotonic within-session elapsed time or timestamp with declared timezone/clock, pack voltage (V), signed current (A), BMS SoC (%), measured battery/pack temperature (°C), available cell-voltage min/max or vectors, source sampling rates, sensor definitions and units. We do not need location traces, routes, VINs or owner information.
2. **Physical independence:** stable anonymous vehicle/pack group keys across sessions and observation periods, plus a documented train/validation/test vehicle split so the same physical car does not leak across cohorts. A yes/no indication of any overlap with prior third-party public field releases would be sufficient; no identifiers requested.
3. **Health reference:** for any cars with independently obtained measured discharge/reference capacity, the measurement protocol, capacity units, date relative to sessions and the relationship to the reported `dq_median`. If no independent reference exists, a brief clarification that this is unavailable would be very useful.
4. **Field fault evidence:** if service-confirmed battery fault events or known-fault-free follow-up controls are available, can you share the label definition, blinded outcome dates and appropriate privacy-preserving linkage to pre-event sensor sessions? If unavailable, we will not describe statistical anomalies as physical faults.
5. **License and redistribution:** whether any source access agreement permits aggregate scientific reporting and code publication **without redistributing raw vehicle telemetry**; we will follow any privacy, consent and research-use conditions.

We are not requesting customer identities, precise GPS, full VINs, full registration plates or access to proprietary infrastructure. We would be grateful for a data dictionary or recommendations even if session-level measurements cannot be shared.

Our present analysis explicitly marks the existing frozen HealthCar BMW 10-second voltage runtime and NASA laboratory-cell discharge-cycle SOH runtime as **incompatible** with the published one-row-per-vehicle summary. We have not produced any external HealthCar model accuracy or failure-risk claims from your data.

Thank you for your research and consideration.

Best regards,  
HealthCar academic research project  
[Sender name and affiliation to be reviewed before any personal correspondence]

---

**Research integrity:** The assistant has **NOT** sent this request. Do not claim an author reply or approval; do not place any non-public source or response in a public repository. If authors cannot share data, retain `battery_g6_accepted=false` and the documented input incompatibility.
