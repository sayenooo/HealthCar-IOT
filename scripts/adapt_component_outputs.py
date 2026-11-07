"""Adapt separate saved event streams and report task-aware semantic checks.

By default save compact summaries/examples; --write-events additionally emits
normalized JSONL per input. No inputs are modified or merged onto one clock.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from healthcar.component_results import adapt_result, ResultInputError, SCHEMA_VERSION


def process_file(path, output, index, write_events, examples):
    source_hash, result_hash = hashlib.sha256(), hashlib.sha256()
    counts, tasks, components = Counter(), Counter(), set()
    partial = output / f'{index:02d}_{path.stem}.adapted.jsonl.partial'
    writer = partial.open('wb') if write_events else None
    count = 0
    try:
        with path.open('rb') as source:
            for line_number, raw in enumerate(source, 1):
                source_hash.update(raw)
                try:
                    event = json.loads(raw)
                    result = adapt_result(event)
                except (ValueError, TypeError) as exc:
                    raise ResultInputError(f'{path.name}:{line_number}: {exc}') from exc
                encoded = (json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
                result_hash.update(encoded)
                if writer:
                    writer.write(encoded)
                count += 1
                counts[result['status']] += 1
                tasks[result['task']] += 1
                components.add(result['identity']['component'])
                examples.setdefault((result['task'], result['status']), result)
        if not count:
            raise ResultInputError(path.name + ': empty stream')
    finally:
        if writer:
            writer.close()
    if write_events:
        partial.rename(partial.with_suffix(''))
    return dict(file=path.name, source_sha256=source_hash.hexdigest(), normalized_sha256=result_hash.hexdigest(),
                records=count, statuses=dict(counts), tasks=dict(tasks), components=sorted(components))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, action='append', required=True)
    parser.add_argument('--output-dir', type=Path, required=True, help='New directory, never overwritten')
    parser.add_argument('--write-events', action='store_true')
    args = parser.parse_args()
    paths = [path.resolve() for path in args.input]
    if len(set(paths)) != len(paths):
        parser.error('duplicate input paths')
    if any(not path.is_file() for path in paths):
        parser.error('all input files must exist')
    try:
        args.output_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error('output directory exists; choose a new one')
    examples, files = {}, []
    report = dict(schema_version=SCHEMA_VERSION, scope='Task-aware saved-result adapter only',
                  fully_integrated=False, ev_component_acceptance_changed=False)
    try:
        for index, path in enumerate(paths, 1):
            files.append(process_file(path, args.output_dir, index, args.write_events, examples))
        report.update(status='passed', records=sum(f['records'] for f in files), files=files,
                      components_present=sorted({c for f in files for c in f['components']}))
    except (ResultInputError, OSError) as exc:
        report.update(status='failed', error=str(exc), completed_files=files)
    (args.output_dir / 'summary.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    if report['status'] == 'passed':
        (args.output_dir / 'examples.json').write_text(json.dumps(list(examples.values()), indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('files', 'completed_files')}, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
