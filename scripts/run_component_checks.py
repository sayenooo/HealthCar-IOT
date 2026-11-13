"""Run the five separate research components against pinned original ZIP packages.

Offline verification, not live inference or G6 vehicle acceptance. Repository
implementations are overlaid onto isolated package copies; source archives stay
untouched. Use a fresh work directory and the integration dependency file.
"""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]

# Declared reproducibility environment, not merely requirements.txt contents.
# These installed distribution versions affect serialized model compatibility,
# pre-processing and numerical reproducibility.
REPRODUCIBILITY_DISTRIBUTIONS = (
    'numpy', 'pandas', 'scipy', 'scikit-learn',
    'joblib', 'pyarrow', 'xlrd', 'thrift', 'threadpoolctl',
)



# Explicit files that define the canonical frozen-source run or its readers.
# The prior code inventory omitted the *original Thermal Parquet decoder* and
# these G5 launchers, so a changed reader or orchestration script could remain
# invisible in two-run code provenance even if event hashes still happened to
# match. Never substitute a generic commit SHA for individual source digests.
CANONICAL_G5_PROVENANCE_FILES = (
    'scripts/read_pinned_thermal_grid.py',
    'scripts/read_pinned_charging_grid.py',
    'scripts/run_g5_offline_scenario.py',
    'scripts/report_verified_runtime_outputs.py',
    'scripts/preflight_g5_environment.py',
    'scripts/run_g5_canonical.py',
    'scripts/run_g5_two_replays.py',
    'scripts/compare_g5_runs.py',
    'scripts/run_g5_g6_windows.ps1',
    'requirements.txt',
    'requirements-integration.txt',
)


def canonical_g5_code_hashes(root=ROOT):
    """Attest every canonical input decoder, launcher and dependency lockfile.

    Called by the original source-bound runner. Missing files are a hard error
    rather than silently omitted provenance in a nominally successful report.
    """
    result = {}
    for relative in CANONICAL_G5_PROVENANCE_FILES:
        path = root / relative
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or unsafe canonical G5 provenance file: ' + relative)
        result[relative] = sha256(path)
    return result


def installed_dependency_versions():
    versions = {}
    for distribution in REPRODUCIBILITY_DISTRIBUTIONS:
        try:
            versions[distribution] = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            versions[distribution] = None
    return versions


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


RUNTIME_RESULT_FILES = {
    "battery": "battery_runtime_results.jsonl",
    "motor": "motor_runtime_results.jsonl",
    "inverter": "inverter_runtime_results.jsonl",
    "thermal": "thermal_runtime_results.jsonl",
    "charging": "charging_runtime_results.jsonl",
}


def bind_runtime_result_streams(work):
    """Pin exact emitted runtime bytes/counts in the successful runner summary.

    This runs only after all 12 original checks pass. SHA-256 catches silent
    row deletion, editing and reordering even when a remaining JSONL record
    still satisfies the result adapter and source-local clock.
    """
    results = {}
    for component, filename in RUNTIME_RESULT_FILES.items():
        path = work / filename
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing/unsafe runtime stream: " + component)
        digest = hashlib.sha256()
        total_bytes, records, last_byte = 0, 0, b""
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                total_bytes += len(block)
                records += block.count(b"\n")
                digest.update(block)
                last_byte = block[-1:]
        if total_bytes == 0 or records == 0 or last_byte != b"\n":
            raise ValueError("Empty/unframed runtime stream: " + component)
        results[component] = {
            "file": filename,
            "sha256": digest.hexdigest(),
            "bytes": total_bytes,
            "records": records,
        }
    return results


def resolve_archives(directory, registry):
    """Identify content by digest; archive filenames may differ after download."""
    found = {}
    wanted = {item['sha256']: component for component, item in registry.items()}
    for path in sorted(directory.glob('*.zip')):
        component = wanted.get(sha256(path))
        if component is not None:
            found.setdefault(component, path)
    missing = sorted(set(registry) - set(found))
    if missing:
        details = ', '.join(f"{c} ({registry[c]['file']})" for c in missing)
        raise ValueError('Missing or hash-mismatched original packages: ' + details)
    return found


def extract_package(archive, destination, expected_root):
    with zipfile.ZipFile(archive) as source:
        # Validate all entries before writing any bytes.
        for info in source.infolist():
            # CPython's ZipInfo may normalize backslashes into '/' in
            # info.filename on Windows. orig_filename retains the unmodified
            # member name. Check BOTH before extracting approved model bytes.
            original_name = info.orig_filename
            path = PurePosixPath(info.filename)
            if (path.is_absolute() or '..' in path.parts
                    or '\\' in original_name or '\\' in info.filename
                    or '\x00' in original_name
                    or not path.parts or path.parts[0] != expected_root
                    or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError('Unsafe archive member: ' + original_name)
        source.extractall(destination)
    return destination / expected_root


def overlay_code(component, package, registry, repository=ROOT):
    paths = registry[component]['overlay_paths']
    if component == 'motor':
        paths = ['scripts/train_motor_models.py', 'scripts/verify_motor_execution.py']
    hashes = {}
    for relative in paths:
        source = repository / 'components' / component / relative
        target = package / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        hashes[str(source.relative_to(repository))] = sha256(source)
    return hashes


def run_step(name, script, args, cwd, logs, timeout):
    command = [sys.executable, str(script), *map(str, args)]
    print('Running ' + name, flush=True)
    log = logs / (name + '.log')
    started = time.perf_counter()
    with log.open('w', encoding='utf-8') as output:
        try:
            result = subprocess.run(command, cwd=cwd, stdout=output, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
            code = result.returncode
            status = 'passed' if code == 0 else 'failed'
        except subprocess.TimeoutExpired:
            code, status = None, 'timeout'
            print(f'Verifier exceeded {timeout}s time limit', file=output, flush=True)
        except OSError as exc:
            # A missing interpreter/working directory or process launch failure
            # is a failed verifier, not an unreported crash. Preserve diagnostics.
            code, status = None, 'failed'
            print(f'Verifier launch error ({type(exc).__name__}): {exc}',
                  file=output, flush=True)
    print(name + ': ' + status, flush=True)
    elapsed = round(time.perf_counter() - started, 6)
    return dict(name=name, status=status, exit_code=code, log=str(log),
                command=command, wall_seconds=elapsed)


def run_verifier_chain(commands, logs, timeout):
    """Fail fast: once any real verification fails, no later heavy task runs.

    Preserve all declared step names with an explicit blocked outcome so the
    final summary remains auditable. A blocked stage is NEVER a pass.
    """
    steps = []
    failure = None
    for name, script, arguments, cwd in commands:
        if failure is not None:
            steps.append(dict(
                name=name, status='blocked', exit_code=None,
                reason='Prerequisite verification did not pass: ' + failure,
            ))
            continue
        step = run_step(name, script, arguments, cwd, logs, timeout)
        steps.append(step)
        if step['status'] != 'passed':
            failure = name
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packages-dir', type=Path, required=True, help='Directory containing the five pinned ZIPs')
    parser.add_argument('--work-dir', type=Path, required=True, help='New directory; an existing directory is never overwritten')
    parser.add_argument('--timeout', type=int, default=1800, help='Maximum seconds per verification step')
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error('--timeout must be positive')
    registry = json.loads((ROOT / 'components/research_packages.json').read_text())['packages']
    try:
        archives = resolve_archives(args.packages_dir.resolve(), registry)
    except ValueError as exc:
        parser.error(str(exc))
    work = args.work_dir.resolve()
    try:
        work.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error('--work-dir already exists; choose a new directory')
    logs = work / 'logs'
    logs.mkdir()
    packages = {}
    code_hashes = {}
    for component, item in registry.items():
        package = extract_package(archives[component], work / 'packages', item['archive_root'])
        packages[component] = package
        code_hashes.update(overlay_code(component, package, registry))
    commands = [
        ('battery', ROOT / 'scripts/verify_battery_saved_replay.py',
         ['--package-root', packages['battery'], '--output', work / 'battery_replay.json',
          '--runtime-output', work / 'battery_runtime_results.jsonl'], ROOT),
        ('motor', packages['motor'] / 'scripts/verify_motor_execution.py', [], packages['motor']),
        ('motor_runtime', ROOT / 'scripts/verify_motor_saved_replay.py',
         ['--package-root', packages['motor'], '--output', work / 'motor_replay.json',
          '--runtime-output', work / 'motor_runtime_results.jsonl'], ROOT),
        ('inverter', packages['inverter'] / 'scripts/verify_inverter_execution.py', [], packages['inverter']),
        ('inverter_runtime', ROOT / 'scripts/verify_inverter_saved_replay.py',
         ['--package-root', packages['inverter'], '--output', work / 'inverter_replay.json',
          '--runtime-output', work / 'inverter_runtime_results.jsonl'], ROOT),
        ('thermal', packages['thermal'] / 'scripts/verify_and_export.py', [], packages['thermal']),
        ('thermal_runtime', ROOT / 'scripts/verify_thermal_saved_replay.py',
         ['--package-root', packages['thermal'], '--output', work / 'thermal_replay.json',
          '--runtime-output', work / 'thermal_runtime_results.jsonl'], ROOT),
        ('charging_monitoring', packages['charging'] / 'scripts/verify_monitoring.py', [], packages['charging']),
        ('charging_session_risk', packages['charging'] / 'scripts/verify_session_risk.py', [], packages['charging']),
        ('charging_runtime', ROOT / 'scripts/verify_charging_saved_replay.py',
         ['--package-root', packages['charging'], '--output', work / 'charging_replay.json',
          '--runtime-output', work / 'charging_runtime_results.jsonl'], ROOT),
    ]
    steps = run_verifier_chain(commands, logs, args.timeout)
    events = [packages['battery'] / 'results/healthcar_battery_events.jsonl',
              packages['motor'] / 'results/models/motor_events.jsonl',
              packages['inverter'] / 'results/models/inverter_events.jsonl',
              packages['thermal'] / 'results/healthcar_common_results.jsonl',
              packages['charging'] / 'results/monitoring/healthcar_charging_results.jsonl',
              packages['charging'] / 'results/session_risk/healthcar_session_risk_results.jsonl']
    if all(step['status'] == 'passed' for step in steps):
        arguments = [arg for path in events for arg in ['--input', str(path)]]
        steps.append(run_step('interface', ROOT / 'scripts/audit_component_outputs.py',
                              arguments + ['--output', work / 'interface_audit.json'], ROOT, logs, args.timeout))
    else:
        steps.append(dict(name='interface', status='blocked', reason='Component verification failed'))
    if steps[-1]['status'] == 'passed':
        steps.append(run_step('result_adapter', ROOT / 'scripts/adapt_component_outputs.py',
                              arguments + ['--output-dir', work / 'adapted'], ROOT, logs, args.timeout))
    else:
        steps.append(dict(name='result_adapter', status='blocked', reason='Interface verification failed'))
    # Include every canonical reader/launcher/lockfile in G6 proof, in
    # addition to underlying model, source bindings and runtime code.
    code_hashes.update(canonical_g5_code_hashes())
    for path in [*ROOT.glob('src/healthcar/*.py'), *ROOT.glob('components/battery/scripts/*.py'),
                 *ROOT.glob('components/motor/scripts/*.py'),
                 *ROOT.glob('components/inverter/scripts/*.py'),
                 *ROOT.glob('components/thermal/scripts/*.py'),
                 *ROOT.glob('components/charging/scripts/*.py'),
                 ROOT / 'components/charging/reference/runtime_sources.json',
                 ROOT / 'scripts/verify_charging_saved_replay.py',
                 ROOT / 'components/thermal/reference/runtime_sources.json',
                 ROOT / 'scripts/verify_thermal_saved_replay.py',
                 ROOT / 'components/inverter/reference/runtime_sources.json',
                 ROOT / 'scripts/verify_inverter_saved_replay.py',
                 ROOT / 'scripts/verify_motor_saved_replay.py',
                 ROOT / 'scripts/verify_battery_saved_replay.py', ROOT / 'scripts/audit_component_outputs.py',
                 ROOT / 'scripts/adapt_component_outputs.py',
                 Path(__file__).resolve()]:
        code_hashes[str(path.relative_to(ROOT))] = sha256(path)
    passed = all(step['status'] == 'passed' for step in steps)
    runtime_streams, integrity_error = None, None
    if passed:
        try:
            runtime_streams = bind_runtime_result_streams(work)
        except (OSError, ValueError) as exc:
            passed = False
            integrity_error = str(exc)
    report = dict(status='passed' if passed else 'failed', scope='Separate research component verification only',
                  ev_component_acceptance_changed=False, fully_integrated=False, python=sys.version,
                  dependency_versions=installed_dependency_versions(),
                  packages={c: dict(file=p.name, sha256=registry[c]['sha256']) for c, p in archives.items()},
                  code_sha256=code_hashes, steps=steps,
                  runtime_stream_binding_version=1 if passed else None,
                  runtime_streams=runtime_streams)
    if integrity_error is not None:
        report['runtime_stream_integrity_error'] = integrity_error
    (work / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Summary: ' + str(work / 'summary.json'), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

