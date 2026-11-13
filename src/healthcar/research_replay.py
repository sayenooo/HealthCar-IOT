"""Source-isolated playback of saved legacy results; never model inference."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path

from healthcar.component_results import adapt_result, ResultInputError

SCHEMA = 'healthcar.saved_replay.v1'


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ResultInputError(message)


def run(manifest_path, output_dir):
    """Fail closed; partial outputs are diagnostic only. Never overwrite a run."""
    manifest_path, output_dir = Path(manifest_path).resolve(), Path(output_dir)
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    require(isinstance(manifest, dict) and set(manifest) == {'schema_version', 'mode', 'streams'}, 'invalid manifest fields')
    require(manifest['schema_version'] == SCHEMA and manifest['mode'] == 'saved_result_playback', 'unsupported schema or mode')
    streams = manifest['streams']
    require(isinstance(streams, list) and streams, 'empty streams')
    ids, paths = set(), set()
    for stream in streams:
        require(isinstance(stream, dict) and set(stream) == {'id', 'path', 'sha256', 'identity', 'time_basis', 'tasks'}, 'invalid stream fields')
        require(isinstance(stream['id'], str) and stream['id'].isascii() and stream['id'].replace('_', '').isalnum(), 'invalid stream id')
        require(stream['id'] not in ids, 'duplicate stream id')
        ids.add(stream['id'])
        require(isinstance(stream['path'], str) and not Path(stream['path']).is_absolute(), 'input path must be relative')
        path = (manifest_path.parent / stream['path']).resolve()
        require(path.is_relative_to(manifest_path.parent), 'input escapes manifest directory')
        require(path not in paths, 'duplicate input path')
        paths.add(path)
        require(isinstance(stream['identity'], dict) and set(stream['identity']) == {'component', 'asset_id', 'source_id', 'asset_type', 'evidence_domain'}, 'invalid identity declaration')
        require(isinstance(stream['tasks'], list) and stream['tasks'] and all(isinstance(t, str) for t in stream['tasks']) and len(set(stream['tasks'])) == len(stream['tasks']), 'invalid task declaration')
    output_dir.mkdir(parents=True, exist_ok=False)
    summary = dict(schema_version=SCHEMA, mode=manifest['mode'], manifest_sha256=digest(raw_manifest),
                   status='failed', fully_integrated=False, ev_component_acceptance_changed=False, streams=[])
    report = ['# HealthCar research playback', '', 'Saved results only: no new model inference or EV validation.',
              'Sources have separate identities and clocks. Playback order is not a shared vehicle timeline.', '']
    try:
        for stream in streams:
            path = (manifest_path.parent / stream['path']).resolve()
            source_hash, output_hash = hashlib.sha256(), hashlib.sha256()
            counts, tasks, previous, seen = Counter(), set(), {}, set()
            partial = output_dir / (stream['id'] + '.jsonl.partial')
            examples = {}
            with path.open('rb') as source, partial.open('wb') as target:
                for line_number, raw in enumerate(source, 1):
                    source_hash.update(raw)
                    try:
                        event = json.loads(raw)
                        result = adapt_result(event)
                        require(result['identity'] == stream['identity'], 'source identity mismatch')
                        require(result['timing']['time_basis'] == stream['time_basis'], 'clock mismatch')
                        require(result['task'] in stream['tasks'], 'undeclared task')
                        stamp = result['timing']['as_of']
                        require(stamp is not None, 'unknown assessment time')
                        clock = datetime.fromisoformat(stamp) if isinstance(stamp, str) else stamp
                        key = (result['task'], result['prediction']['horizon'])
                        require(key not in previous or clock > previous[key], 'duplicate or out-of-order task time')
                        fingerprint = digest(encoded(event))
                        require(fingerprint not in seen, 'duplicate event')
                        seen.add(fingerprint)
                        previous[key] = clock
                        data = encoded(result)
                        target.write(data)
                        output_hash.update(data)
                        counts[result['status']] += 1
                        counts['records'] += 1
                        counts['notifications'] += int(result['decision']['notification'])
                        tasks.add(result['task'])
                        examples.setdefault((result['task'], result['status']), result)
                    except (ValueError, TypeError, KeyError) as exc:
                        raise ResultInputError(f"{stream['id']}:{line_number}: {exc}") from exc
            require(counts['records'] > 0, 'empty input stream')
            require(source_hash.hexdigest() == stream['sha256'], 'source hash mismatch: ' + stream['id'])
            require(tasks == set(stream['tasks']), 'declared task absent: ' + stream['id'])
            partial.rename(partial.with_suffix(''))
            summary['streams'].append(dict(id=stream['id'], identity=stream['identity'], time_basis=stream['time_basis'],
                tasks=sorted(tasks), counts=dict(counts), source_sha256=source_hash.hexdigest(), output_sha256=output_hash.hexdigest()))
            report += ['## ' + stream['id'], '', 'Identity: `' + json.dumps(stream['identity'], ensure_ascii=False) + '`',
                       '', 'Clock: ' + stream['time_basis'], '', 'Counts: `' + json.dumps(dict(counts)) + '`', '']
            for result in examples.values():
                report += ['```json', json.dumps({k: result[k] for k in ('task', 'status', 'unavailable_reason', 'timing', 'observation', 'prediction', 'decision')}, indent=2, ensure_ascii=False), '```', '']
        summary['status'] = 'passed'
    except (OSError, ValueError, TypeError, KeyError) as exc:
        summary['error'] = str(exc)
        report += ['## FAILED', '', str(exc), '', 'Do not consume this run as complete.']
    (output_dir / 'summary.json').write_bytes(encoded(summary))
    (output_dir / 'report.md').write_text('\n'.join(report), encoding='utf-8')
    return summary
