"""Build a source-aware research demo from a *completed* 12-step offline run.

This is a read-only, bounded presentation of independently scoped research
streams, not a joined vehicle state, a live adapter, or G6 acceptance.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from healthcar.component_results import SCHEMA_VERSION, TASKS, UNAVAILABLE


COMPONENT_STREAMS = {
    'battery': 'battery_runtime_results.jsonl',
    'motor': 'motor_runtime_results.jsonl',
    'inverter': 'inverter_runtime_results.jsonl',
    'thermal': 'thermal_runtime_results.jsonl',
    'charging': 'charging_runtime_results.jsonl',
}
RUNTIME_TASKS = {
    'battery': {'voltage_monitoring'},
    'motor': {'bearing_condition_monitoring', 'future_vibration_indicator'},
    'inverter': {'conditional_vce_monitoring', 'future_vce_indicator'},
    'thermal': {'coolant_inlet_temperature_monitoring', 'coolant_inlet_temperature_forecast'},
    'charging': {'charging_current_response_monitoring',
                 'charging_current_response_expectation', 'session_technical_termination_risk'},
}

REQUIRED_STEPS = (
    'battery', 'motor', 'motor_runtime', 'inverter', 'inverter_runtime',
    'thermal', 'thermal_runtime', 'charging_monitoring',
    'charging_session_risk', 'charging_runtime', 'interface', 'result_adapter',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_checkpoint(directory):
    path = directory / 'summary.json'
    checkpoint = json.loads(path.read_text(encoding='utf-8'))
    require(checkpoint.get('status') == 'passed', 'full runner summary is not passed')
    steps = checkpoint.get('steps')
    require(isinstance(steps, list) and len(steps) == len(REQUIRED_STEPS),
            'expected a full 12-step checkpoint')
    require(tuple(s.get('name') for s in steps) == REQUIRED_STEPS and
            all(s.get('status') == 'passed' and s.get('exit_code') == 0 for s in steps),
            'incomplete or changed verification steps')
    require(checkpoint.get('fully_integrated') is False and
            checkpoint.get('ev_component_acceptance_changed') is False,
            'runner scope flags do not match research-only contract')
    require(set(checkpoint.get('packages', {})) == set(COMPONENT_STREAMS),
            'missing pinned package provenance')
    for component, data in checkpoint['packages'].items():
        require(isinstance(data, dict) and isinstance(data.get('sha256'), str) and
                len(data['sha256']) == 64, 'invalid package digest for ' + component)
    hashes = checkpoint.get('runtime_stream_sha256')
    require(isinstance(hashes, dict) and set(hashes) == set(COMPONENT_STREAMS),
            'missing complete runtime stream digest manifest')
    for component, digest in hashes.items():
        require(isinstance(digest, str) and len(digest) == 64 and
                all(ch in '0123456789abcdef' for ch in digest),
                'invalid runtime digest: ' + component)
    return checkpoint


def finite_tree(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite_tree(v) for v in value.values())
    if isinstance(value, list):
        return all(finite_tree(v) for v in value)
    return True


def check_result(result, component, line_number):
    prefix = f'{component}:{line_number}: '
    require(isinstance(result, dict) and result.get('schema_version') == SCHEMA_VERSION,
            prefix + 'unexpected result schema')
    require(finite_tree(result), prefix + 'nonfinite result')
    task = result.get('task')
    require(task in TASKS and TASKS[task].component == component,
            prefix + 'task/component is not source-scoped')
    require(task in RUNTIME_TASKS[component], prefix + 'unsupported task for this runtime stream')
    spec = TASKS[task]
    identity = result.get('identity')
    require(isinstance(identity, dict) and identity.get('component') == component,
            prefix + 'invalid component identity')
    for key in ('asset_id', 'source_id', 'asset_type', 'evidence_domain'):
        require(isinstance(identity.get(key), str) and bool(identity[key].strip()),
                prefix + 'missing source identity ' + key)
    require(identity['asset_type'] == spec.asset_type, prefix + 'asset type mismatch')
    timing = result.get('timing')
    prediction = result.get('prediction')
    require(isinstance(timing, dict) and timing.get('time_basis') == spec.time_basis,
            prefix + 'source clock mismatch')
    require(isinstance(prediction, dict) and
            prediction.get('kind') == spec.kind and
            prediction.get('target') == spec.target and
            prediction.get('unit') == spec.unit and
            prediction.get('horizon_unit') == spec.horizon_unit and
            type(prediction.get('horizon')) in (float, int) and
            prediction['horizon'] in spec.horizons,
            prefix + 'task prediction contract mismatch')
    require(result.get('physical_failure_probability') is None,
            prefix + 'unsupported physical failure probability')
    scope = result.get('scope')
    require(isinstance(scope, dict) and scope.get('evidence') == 'research_only' and
            scope.get('fully_integrated') is False and
            scope.get('ev_component_acceptance_changed') is False,
            prefix + 'unexpected acceptance claim')
    decision = result.get('decision')
    require(isinstance(decision, dict) and
            type(decision.get('review')) is bool and
            type(decision.get('notification')) is bool and
            isinstance(decision.get('recommendation'), str) and
            bool(decision['recommendation'].strip()) and
            (not decision['notification'] or decision['review']),
            prefix + 'invalid owner decision')
    status = result.get('status')
    if status == 'unavailable':
        require(result.get('unavailable_reason') in UNAVAILABLE and
                result.get('data_quality') == result['unavailable_reason'] and
                prediction.get('value') is None and prediction.get('interval') is None and
                result.get('event_probability') is None and
                not decision['review'] and not decision['notification'],
                prefix + 'unavailable output carries an unsupported claim')
    elif status == 'available':
        require(result.get('unavailable_reason') is None and
                result.get('data_quality') == spec.valid_quality and
                prediction.get('value') is not None and
                isinstance(result.get('model'), dict) and
                bool(result['model'].get('name')) and bool(result['model'].get('version')),
                prefix + 'available output has invalid model/quality')
        if spec.kind == 'event_probability':
            event = result.get('event_probability')
            require(isinstance(event, dict) and
                    event.get('definition') == 'reported technical session termination within 30 min, not physical component failure' and
                    type(event.get('value')) in (int, float) and
                    event['value'] == prediction['value'] and 0 <= event['value'] <= 1,
                    prefix + 'invalid technical termination probability')
        else:
            require(result.get('event_probability') is None,
                    prefix + 'probability on non-event task')
    else:
        raise ValueError(prefix + 'unsupported result status')
    return (identity['asset_type'], identity['evidence_domain'],
            identity['asset_id'], identity['source_id'], spec.time_basis)


def summarize_stream(path, component):
    require(path.is_file() and not path.with_suffix(path.suffix + '.partial').exists(),
            'missing or interrupted runtime stream: ' + path.name)
    digest = hashlib.sha256()
    statuses, tasks, reasons = Counter(), Counter(), Counter()
    sources = set()
    examples = {}
    notifications = count = 0
    with path.open('rb') as handle:
        for line_number, raw in enumerate(handle, 1):
            digest.update(raw)
            try:
                result = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
                source = check_result(result, component, line_number)
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f'{path.name}:{line_number}: {exc}') from exc
            sources.add(source)
            count += 1
            statuses[result['status']] += 1
            tasks[result['task']] += 1
            if result['unavailable_reason']:
                reasons[result['unavailable_reason']] += 1
            notifications += result['decision']['notification']
            key = (result['task'], result['status'])
            if key not in examples:
                examples[key] = dict(task=result['task'], status=result['status'],
                    identity=result['identity'], source_clock_basis=result['timing']['time_basis'],
                    as_of=result['timing']['as_of'], prediction=result['prediction'],
                    unavailable_reason=result['unavailable_reason'],
                    recommendation=result['decision']['recommendation'])
    require(count > 0, path.name + ': empty stream')
    return dict(file=path.name, sha256=digest.hexdigest(), records=count,
                source_lanes=len(sources), statuses=dict(sorted(statuses.items())),
                tasks=dict(sorted(tasks.items())), unavailable_reasons=dict(sorted(reasons.items())),
                notifications=notifications, examples=list(examples.values()))


def render_markdown(report):
    lines = [
        '# HealthCar — source-aware research demonstration', '',
        '**Scope:** reproducible, independently scoped offline research; not one connected EV, live diagnosis or deployment.',
        '', 'This report is based on a completed 12-step offline checkpoint. Its five runtime streams are **not joined** by timestamp or asset identifier across domains.',
        'An available prediction means the model produced a scoped estimate; it does not mean the component is healthy.',
        'An unavailable result is not converted into zero risk or a maintenance decision.',
        '', '## Component coverage', '',
        '| Component | Results | Available | Unavailable | Notifications | Source lanes |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for component, data in report['components'].items():
        lines.append(f"| {component.title()} | {data['records']:,} | {data['statuses'].get('available', 0):,} | {data['statuses'].get('unavailable', 0):,} | {data['notifications']:,} | {data['source_lanes']:,} |")
    lines.extend(['', '## Research tasks and limitations', ''])
    limits = {
        'battery': 'BMW road-voltage runtime only; lab SOH and NC2023 EV anomaly acceptance remain separate and open.',
        'motor': 'Laboratory bearing state and vibration indicator; not validated EV motor fault/RUL.',
        'inverter': 'Four laboratory IGBT devices, not a complete EV inverter.',
        'thermal': 'Temperature forecasting on source CUPRA Born recordings; no verified cooling-system fault labels.',
        'charging': 'Controlled current and technical termination codes; neither establishes hardware failure probability.',
    }
    for component, data in report['components'].items():
        lines.append(f"### {component.title()}")
        lines.append('')
        lines.append('Tasks: ' + ', '.join(f'`{k}` ({n:,})' for k, n in data['tasks'].items()) + '.')
        lines.append('')
        lines.append('Boundary: ' + limits[component])
        if data['unavailable_reasons']:
            lines.append('')
            lines.append('Unavailable reasons: ' + ', '.join(f'`{k}` ({n:,})' for k, n in data['unavailable_reasons'].items()) + '.')
        lines.append('')
    lines.extend([
        '## Verification and next gates', '',
        '- The original runner checkpoint reports all 12 configured steps passed; this script only summarizes the emitted results.',
        '- Five original package SHA-256 values and each runtime JSONL SHA-256 are recorded in `summary.json`.',
        '- Full-vehicle G5 integration, independent EV-component acceptance and G6 scientific validation are **not** established by this report.',
        '- Next: obtain independent physical-EV fault/service evidence; verify source-aware sequential operation on a genuine EV; review owner-facing actions and real failure outcomes.',
        '',
    ])
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner-dir', type=Path, required=True, help='Existing completed 12-step run directory')
    parser.add_argument('--output-dir', type=Path, required=True, help='Fresh separate output directory')
    args = parser.parse_args(argv)
    runner = args.runner_dir.resolve()
    output = args.output_dir.resolve()
    if output == runner or output.is_relative_to(runner):
        parser.error('output directory must be outside runner evidence')
    try:
        require(not output.exists(), 'output directory already exists')
        checkpoint = read_checkpoint(runner)
        components = {component: summarize_stream(runner / filename, component)
                      for component, filename in COMPONENT_STREAMS.items()}
        for component, info in components.items():
            require(info['sha256'] == checkpoint['runtime_stream_sha256'][component],
                    'runtime output changed since successful checkpoint: ' + component)
        report = dict(status='research_demo_ready',
                      scope='Source-aware retrospective research streams only; not one EV or G6 acceptance',
                      fully_integrated=False, ev_component_acceptance_changed=False,
                      verified_steps=list(REQUIRED_STEPS),
                      package_sha256={k: checkpoint['packages'][k]['sha256'] for k in COMPONENT_STREAMS},
                      components=components)
        output.mkdir(parents=True, exist_ok=False)
        (output / 'summary.json').write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        (output / 'README.md').write_text(render_markdown(report), encoding='utf-8')
        print('Research demo: ' + str(output / 'README.md'))
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print('Research demo blocked: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
