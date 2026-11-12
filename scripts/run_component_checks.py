"""Run the five separate research components against pinned original ZIP packages.

Offline verification, not live inference or G6 vehicle acceptance. Repository
implementations are overlaid onto isolated package copies; source archives stay
untouched. Use a fresh work directory and the integration dependency file.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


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
            path = PurePosixPath(info.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in info.filename
                    or not path.parts or path.parts[0] != expected_root
                    or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError('Unsafe archive member: ' + info.filename)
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
    with log.open('w', encoding='utf-8') as output:
        try:
            result = subprocess.run(command, cwd=cwd, stdout=output, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
            code = result.returncode
            status = 'passed' if code == 0 else 'failed'
        except subprocess.TimeoutExpired:
            code, status = None, 'timeout'
    print(name + ': ' + status, flush=True)
    return dict(name=name, status=status, exit_code=code, log=str(log), command=command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packages-dir', type=Path, required=True, help='Directory containing the five pinned ZIPs')
    parser.add_argument('--work-dir', type=Path, required=True, help='New directory; an existing directory is never overwritten')
    parser.add_argument('--timeout', type=int, default=900, help='Maximum seconds per verification step')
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
    steps = [run_step(name, script, arguments, cwd, logs, args.timeout)
             for name, script, arguments, cwd in commands]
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
    # Include runtime code, source bindings and orchestration actually used.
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
    runtime_stream_sha256 = {}
    runtime_stream_integrity_error = None
    if passed:
        # Pin the exact normalized runtime files accepted by the completed run.
        # A later research demo must reject post-checkpoint changes to these files.
        for component in ('battery', 'motor', 'inverter', 'thermal', 'charging'):
            path = work / f'{component}_runtime_results.jsonl'
            try:
                if not path.is_file() or path.stat().st_size == 0:
                    raise ValueError('missing or empty verified runtime stream: ' + str(path))
                runtime_stream_sha256[component] = sha256(path)
            except (ValueError, OSError) as exc:
                passed = False
                runtime_stream_integrity_error = str(exc)
                runtime_stream_sha256 = {}
                break
    report = dict(status='passed' if passed else 'failed', scope='Separate research component verification only',
                  ev_component_acceptance_changed=False, fully_integrated=False, python=sys.version,
                  packages={c: dict(file=p.name, sha256=registry[c]['sha256']) for c, p in archives.items()},
                  code_sha256=code_hashes, runtime_stream_sha256=runtime_stream_sha256,
                  runtime_stream_integrity_error=runtime_stream_integrity_error, steps=steps)
    (work / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Summary: ' + str(work / 'summary.json'), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

