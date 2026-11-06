# Imported component code and common runner — 6 November 2026

Base commit: `a91583d6c45ce4f8740932f7a1d5e02c040d244e`.

The Inverter, Thermal and Charging execution/preparation scripts, protocols and source metadata are now in the repository. All **36 imported files** were compared byte-for-byte with their original ZIP contents and match the SHA-256 values in each component's `IMPORT_PROVENANCE.json`. Original packaging/report-generation utilities, raw data, model objects and large results remain in the archives.

The new [common runner](../../scripts/run_component_checks.py) completed seven steps using repository code in isolated copies of all five original packages:

| Step | Result |
|---|---|
| Battery frozen BMW replay | Passed; 555 windows, 8 trips, unchanged notifications |
| Motor verifier | Passed; 17 independently rerun checks + 55 preserved core checks inspected |
| Inverter execution verifier | Passed; 109 checks |
| Thermal verifier/export | Passed; 125 checks |
| Charging monitoring verifier/export | Passed; 43 checks |
| Charging session-risk verifier/export | Passed; 36 checks |
| Shared saved-stream interface audit | Passed; 776,301 events across 6 streams |

The resulting interface audit is identical to the [preceding audit JSON](../integration_20261106/interface_audit.json), including all six output-file hashes. Every original input ZIP's hash was unchanged after execution. No research metric, threshold or fitted model was changed by the code import.

The root test suite passed **120 tests** on Python 3.12. New launcher tests cover changed archive bytes, filenames independent of identity, path traversal, wrong archive roots, symbolic links, failed subprocesses, and preservation of existing working directories. The suite is included in the existing Python 3.11/3.12 CI workflow; the full package-dependent runner is a separately executed local check.

[run_summary.json](run_summary.json) records the executed steps, archive hashes and exact repository-code hashes. Local absolute prefixes have been replaced with `<repository>` and `<run_directory>` for portability; no step result has been changed. Dependency versions are pinned in [requirements-integration.txt](../../requirements-integration.txt); the execution environment is the one recorded in the [preceding verification summary](../integration_20261106/verification_summary.json).

Reproduction: follow [COMPONENT_RUNNER.md](../../docs/COMPONENT_RUNNER.md). The original private packages are required; the repository alone does not contain the large measurement files or frozen model objects.

This closes the code-import/common-verification-runner engineering task. It does **not** close Battery EV validation, field validation of the other components, or final HealthCar vehicle integration. The next engineering task is a task-specific live adapter interface with explicit observation timing and unavailable-input behavior; acceptance still follows the [research gates](../../plans/NEXT_RESEARCH_GATES.md).
