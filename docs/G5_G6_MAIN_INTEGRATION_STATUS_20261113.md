# HealthCar G5/G6 integration status — 13 November 2026

**RESEARCH / EXPERIMENTAL CODE, NOT A COMPLETED EV FAILURE VALIDATION.**

The current `main` branch contains a five-source offline orchestration,
source-aware input runners, strict source/event identity boundaries, runtime
inventory, archive preflight, and a completed original four-CUPRA Thermal
stateful two-run source replay. These modules are intended for continued
evaluation rather than on-vehicle deployment.

## Verified scoped progress

- Frozen original package SHA-256 validation: **5/5 original source ZIPs**
  confirmed in the private research environment; originals are not in GitHub.
- Battery/Motor/Inverter original model-score replay: available in their
  component-specific reports, without treating lab sources as road EV failures.
- Charging B: two independent full **155,841-event**, 92-post historical
  source-model comparisons; code integrated via [merged PR #20](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/20).
- Thermal: two complete **362,316-event** original stateful source-bound runs
  with matching SHA-256, historical reference forecasts and quality checks.
  SHA-specific ambient clock fix merged from [PR #19](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/19).
- Local engineering test sample: **52/52 PASS** against available research
  snapshot using Python 3.13.5. The entire current GitHub PR-head test suite
  has *not* completed a fresh green run.

## Unresolved acceptance gates

- **GitHub CI: BLOCKED at runner allocation**, not at Python tests:
  minimal no-dependency Ubuntu 22.04/24.04 workflow got `runner_id=0`,
  zero steps; see [Issue #18](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/18). Rerunning requires
  resolving GitHub-hosted runner eligibility. Code changes do not repair
  account billing/permission restrictions.
- **G5 full original-source two-pass 12/12: NOT ACCEPTED.** Canonical
  integration preflight requires Python 3.11/3.12 and exact pinned external
  dependencies including PyArrow 26.0.0 and xlrd 2.0.1. The available
  research host has Python 3.13.5 and lacks these packages; full G5 run
  correctly fails closed before loading any models.
- **G6 physical EV fault acceptance: NOT ACCEPTED.** Original source
  datasets come from different experimental assets; there is no one unified
  diagnosed physical EV failure/control cohort across Battery, Motor,
  Inverter, Thermal and Charging.
- The former child branches #16 and #17 were rebased as new
  [merged PR #21](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/21)
  (canonical G5/G6 code) and
  [merged PR #20](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/20)
  (Charging B). The old draft PRs #16 and #17 were closed as superseded.
  Diagnostic runner-only and temporary source-export workflows from #16
  were intentionally not integrated.

The integration research code was merged into `main` as [PR #14](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/14) and follow-ups #19, #20 and #21.
**Merging is not a scientific PASS and does not clear the above gates**.
Keep the original private model ZIPs and full raw records out of GitHub.
