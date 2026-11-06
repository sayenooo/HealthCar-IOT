"""Read-only interface audit of separate saved research event streams.

This checks selected common invariants, not model correctness or whole-EV
acceptance. Input paths are explicit; streams are never merged onto one clock.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path


REQUIRED = set('asset_id source_id asset_type component task time_basis as_of target horizon horizon_unit observed estimate unit interval data_quality model model_version review notification recommendation evidence_domain fault_probability'.split())
COMPONENTS = {'battery', 'motor', 'inverter', 'thermal', 'charging'}


def finite_tree(value):
    if isinstance(value, float) and not math.isfinite(value):
        return False
    if isinstance(value, dict):
        return all(finite_tree(v) for v in value.values())
    if isinstance(value, list):
        return all(finite_tree(v) for v in value)
    return True


def validate_event(event):
    if not isinstance(event, dict) or not REQUIRED.issubset(event):
        raise ValueError('missing common contract fields')
    if not finite_tree(event):
        raise ValueError('nonfinite number')
    for key in ('asset_id', 'source_id', 'asset_type', 'component', 'task', 'time_basis',
                'target', 'horizon_unit', 'unit', 'data_quality', 'model_version',
                'recommendation', 'evidence_domain'):
        if not isinstance(event[key], str) or not event[key].strip():
            raise ValueError('empty or non-string ' + key)
    if event['component'] not in COMPONENTS:
        raise ValueError('unknown component')
    for key in ('review', 'notification'):
        if type(event[key]) is not bool:
            raise ValueError('non-boolean ' + key)
    if event['notification'] and not event['review']:
        raise ValueError('notification without review')
    if type(event['horizon']) not in (float, int) or event['horizon'] < 0:
        raise ValueError('invalid horizon')
    if type(event['as_of']) not in (str, float, int) or event['as_of'] == '':
        raise ValueError('missing issue time')
    if event['estimate'] is None and (event['interval'] is not None or event['notification']):
        raise ValueError('unavailable estimate carries interval or notification')
    probability = event['fault_probability']
    if probability is not None:
        if type(probability) not in (float, int) or not 0 <= probability <= 1:
            raise ValueError('invalid probability')
        # The only current defined probability is a charging-session end code.
        if (event['component'] != 'charging' or event['task'] != 'session_technical_termination_risk'
                or not event.get('probability_definition') or event['observed'] is not None):
            raise ValueError('undefined or outcome-contaminated probability')


def audit_file(path):
    counters = {k: Counter() for k in ('components', 'tasks', 'asset_types', 'time_bases', 'data_quality')}
    fields = dict(components='component', tasks='task', asset_types='asset_type',
                  time_bases='time_basis', data_quality='data_quality')
    n = notifications = unavailable = 0
    extensions = set()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for line_number, raw in enumerate(stream, 1):
            digest.update(raw)
            try:
                event = json.loads(raw)
                validate_event(event)
            except (ValueError, TypeError) as exc:
                raise ValueError(f'{path.name}:{line_number}: {exc}') from exc
            n += 1
            notifications += event['notification']
            unavailable += event['estimate'] is None
            extensions.update(set(event) - REQUIRED)
            for key, field in fields.items():
                counters[key][event[field]] += 1
    if not n:
        raise ValueError(f'{path.name}: empty event stream')
    return dict(file=path.name, sha256=digest.hexdigest(), events=n,
                notifications=notifications, unavailable_estimates=unavailable,
                extension_fields=sorted(extensions), **counters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    files = [audit_file(path) for path in args.input]
    present = {component for result in files for component in result['components']}
    missing = sorted(COMPONENTS - present)
    summary = dict(scope='Saved-stream interface checks only; no unified vehicle replay or G6 acceptance.',
                   all_supplied_streams_passed=True, all_five_components_present=not missing,
                   missing_components=missing, events=sum(x['events'] for x in files), files=files)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, indent=2))
    return 2 if missing else 0


if __name__ == '__main__':
    raise SystemExit(main())
