# HealthCar-IOT — defense readiness audit (12 December 2026 KST)

Scope: read-only GitHub review of main `057b30c1f12b8121f7e71b20c64f8c470ce97ae2`, plus a targeted defense candidate. Not a new local historical or physical-EV acceptance.

## Baseline evidence

- [Research integrity](https://github.com/sayenooo/HealthCar-IOT/actions/runs/48835954551) and [browser acceptance](https://github.com/sayenooo/HealthCar-IOT/actions/runs/48835954389) succeeded on the reviewed main.
- [IoT smoke](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47789818030) succeeded at `af61553100c000892d13e6ab265a55bab5d65949`. The comparison to reviewed main contains only README and portfolio cover changes. Fresh IoT CI still required on the defense candidate.
- No open PRs or published releases at audit start; main not protected.
- [Browser demo artifact](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47791241068) exists on a separate demo branch, unexpired at review. Its contents have not been inspected; do not equate fixture video with archive-backed live evidence.

## Changes in candidate

- Windows defense launcher defaults to existing native MQTT, with explicit -Docker alternative, port checks and optional -NoBrowser. TCP readiness is not protocol validation.
- IoT workflow runs for every pull request and main push; PowerShell parse check added. No model or agent policy changes.
- Native launcher documentation aligned. Candidate checks must complete successfully before merging.

## Rubric and evidence

| Criterion | Points | Evidence / remaining gate |
|---|---:|---|
| End-to-end loop | 25 | Bounded local archive-backed run documented; fresh timed Windows run pending |
| Agent quality and safety | 20 | Deterministic five-result contextual policy, approval and simulated dispatch; fresh operator observation pending |
| Data and detection | 15 | Historical source-specific evidence, baseline results; no physical EV diagnosis |
| Demo, pitch, documentation | 15 | Actual cockpit and scripts present; final timed recording and rehearsal pending |
| Contract compliance | 10 | Local contract documented; official classroom broker and ACLs not supplied |
| Presentation | 10 | Final approved three-slide PPTX and video publication pending |
| Understanding and AI use | 5 | Verify disclosure, student contribution and code walkthrough |

## Student rehearsal (Windows, native broker)

From the repository root, with the authorized Motor archive in Downloads, .venv-iot and local Mosquitto service running:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_defense_live.ps1 -Manual
```

1. Open the printed research URL. Distinguish synthetic cockpit from actual historical Paderborn evidence.
2. Wait for Manual review readiness. Open the printed review page, enter the private local token (do not record it).
3. Approve one request, reject the other with reasons; dispatch and verify exactly one simulated acknowledgement. Repeat dispatch must not duplicate execution.
4. Export evidence using the actual printed directory and `python -m iot.defense_evidence_export --run-dir "<printed path>" --mode manual` in the prepared environment. Require all eight checks; do not copy previous results as new results.
5. Capture run-specific screenshots and the real browser recording without credentials, tokens, private paths or archive contents.
6. If the live run fails, use the standard cockpit and clearly identified recorded evidence. Never present synthetic or recorded outputs as fresh MQTT or physical telemetry.

See [integrated demo guide](../../iot/DEFENSE_LIVE.md), [7 Dec student-reported evidence](../../iot/DEFENSE_ACCEPTANCE_2026-12-07.md), [rubric](../../iot/COURSE_RUBRIC.md) and [recording script](DEMO_SCRIPT.md).

## Freeze gate for 14 December

- [ ] Candidate CI: research, IoT and browser success on the same candidate.
- [ ] Native Windows archive-backed rehearsal and new evidence reviewed.
- [ ] Instructor classroom contract verified if required (external dependency).
- [ ] Final report and three-slide presentation approved; actual three-minute demo recorded; offline fallback ready.
- [ ] Student completes timed rehearsal, verifies attribution and AI-use disclosure.
- [ ] Pin exact accepted commit and retain the previous baseline. Do not merge research changes from BDAPP immediately before defense.

No new full archive replay, production deployment, field validation, classroom acceptance or final grade is claimed here.
