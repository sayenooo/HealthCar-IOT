"""One command: verify 5 pinned ZIPs, execute G5 twice, compare original streams.

Offline research reproducibility only. Never combines lab assets into a vehicle,
changes model weights, or accepts physical-EV fault validation.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from preflight_g5_environment import evaluate
from run_g5_canonical import execute
from healthcar.g5_reproducibility import compare


def run_twice(manifest, packages_dir, output_root, *, timeout=1800,
              checker=evaluate, single_run=execute, comparator=compare):
    # Resolve only AFTER detecting aliases: a dangling output symlink can
    # otherwise appear to be a fresh, safe output directory.
    raw_manifest = Path(manifest)
    raw_source = Path(packages_dir)
    raw_out = Path(output_root)
    if any(p.is_symlink() for p in (raw_manifest, raw_source, raw_out)):
        raise ValueError('G5 manifest, source and output symlinks are forbidden')
    sources = raw_source.resolve()
    out = raw_out.resolve()
    if (out.exists() or not out.parent.is_dir() or out == sources
            or out.is_relative_to(sources) or sources.is_relative_to(out)
            or out.is_relative_to(ROOT)):
        raise ValueError('Use a fresh output directory outside sources/repository')
    if type(timeout) is not int or not 0 < timeout <= 1800:
        raise ValueError('Only positive integer stage timeouts <= 1800 are supported')
    preflight = checker(sources)
    if (not isinstance(preflight, dict) or preflight.get('status') != 'ready'
            or preflight.get('original_sources_verified') is not True
            or preflight.get('verified_original_package_count') != 5
            or preflight.get('python_supported') is not True
            or preflight.get('issues') != []
            or preflight.get('do_not_consume') is not False):
        # Surface only stable diagnostic issue codes. Never expose private ZIP
        # file locations or model source records from a failed preflight.
        issues = preflight.get('issues') if isinstance(preflight, dict) else None
        safe_issues = []
        for item in (issues if isinstance(issues, list) else []):
            if isinstance(item, str) and (
                item in {'unsupported_python_version',
                         'unsafe_or_missing_packages_directory',
                         'incomplete_or_unsafe_source_archives',
                         'missing_or_hash_mismatched_original_archives'}
                or (item.startswith('dependency_mismatch:') and
                    item.partition(':')[2] in {
                        'numpy', 'pandas', 'scipy', 'scikit-learn',
                        'joblib', 'pyarrow', 'xlrd'})
            ):
                safe_issues.append(item)
        return dict(status='blocked', do_not_consume=True,
                    stage='five_original_sources_and_canonical_environment',
                    issues=sorted(set(safe_issues)) or ['invalid_preflight_attestation'],
                    g5_full_acceptance=False, g6_independent_ev_acceptance=False)
    out.mkdir(exist_ok=False)
    summary = dict(schema_version='healthcar.g5_two_source_replays.v1',
                   status='failed', do_not_consume=True,
                   scope='two_original_source_separated_research_replays',
                   runs_completed=0, g5_full_acceptance=False,
                   g6_independent_ev_acceptance=False,
                   independent_physical_ev_fault_validation=False)

    def save():
        (out / 'two_run_summary.json').write_text(
            json.dumps(summary, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    try:
        for index in (1, 2):
            target = out / f'original_run_{index}'
            result = single_run(manifest, sources, target, timeout=timeout)
            if not isinstance(result, dict) or result.get('status') != 'passed' \
                    or result.get('original_five_verifiers_completed') is not True \
                    or result.get('post_run_inventory_completed') is not True \
                    or result.get('do_not_consume') is not False:
                summary['failed_run'] = index
                summary['stage'] = 'original_five_archive_execution_or_inventory'
                save()
                return summary
            summary['runs_completed'] = index
            save()
        comparison = comparator(out / 'original_run_1', out / 'original_run_2')
        if not isinstance(comparison, dict) or comparison.get('status') != 'matched' \
                or comparison.get('stream_mismatches') != [] \
                or comparison.get('record_count_mismatches') != [] \
                or comparison.get('provenance_mismatches') != []:
            summary['stage'] = 'two_run_provenance_or_stream_comparison'
            save()
            return summary
        summary['status'] = 'matched'
        summary['do_not_consume'] = False
        summary['stage'] = 'both_original_five_archive_replays_and_byte_comparison'
        summary['source_separated'] = True
        summary['scoped_g6_reproducibility'] = True
        save()
        return summary
    except (ValueError, TypeError, KeyError, OSError) as exc:
        summary['stage'] = 'exception_in_original_run_or_comparison'
        summary['error_type'] = type(exc).__name__
        save()
        return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--packages-dir', type=Path, required=True)
    p.add_argument('--output-root', type=Path, required=True)
    p.add_argument('--manifest', type=Path,
                   default=ROOT / 'examples/g5_offline/scenario.json')
    p.add_argument('--timeout', type=int, default=1800)
    args = p.parse_args(argv)
    try:
        result = run_twice(args.manifest, args.packages_dir, args.output_root,
                           timeout=args.timeout)
    except (ValueError, OSError, TypeError) as exc:
        print('G5/G6 TWO-RUN BLOCKED: ' + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['status'] == 'matched' else (2 if result['status'] == 'blocked' else 1)


if __name__ == '__main__':
    raise SystemExit(main())
