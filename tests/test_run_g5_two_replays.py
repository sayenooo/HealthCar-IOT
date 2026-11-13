"""The two-run G5/G6 orchestrator never promotes partial or corrupted runs."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from run_g5_two_replays import run_twice


def ready(_):
    return dict(status='ready', original_sources_verified=True,
                verified_original_package_count=5, python_supported=True,
                issues=[], do_not_consume=False)


def passed(*_, **__):
    return dict(status='passed', original_five_verifiers_completed=True,
                post_run_inventory_completed=True, do_not_consume=False)


def matching(*_):
    return dict(status='matched', stream_mismatches=[],
                record_count_mismatches=[], provenance_mismatches=[])


def test_bad_environment_never_creates_output(tmp_path):
    touched = []
    result = run_twice('manifest', tmp_path/'sources', tmp_path/'new',
                       checker=lambda _:dict(status='blocked'),
                       single_run=lambda *_a,**_k:touched.append(True))
    assert result['status']=='blocked'
    assert not touched and not (tmp_path/'new').exists()


def test_two_separate_verified_runs_are_required(tmp_path):
    calls=[]
    def run(_manifest,_source,target,**opts):
        calls.append((target,opts['timeout']))
        return passed()
    result=run_twice('manifest',tmp_path/'sources',tmp_path/'new',
                     checker=ready,single_run=run,comparator=matching)
    assert result['status']=='matched' and result['runs_completed']==2
    assert len(calls)==2 and calls[0][0]!=calls[1][0]
    assert result['g5_full_acceptance'] is False
    assert (tmp_path/'new/two_run_summary.json').is_file()


def test_failed_first_run_blocks_second_run_and_comparison(tmp_path):
    calls=[]
    def fail(_manifest,_source,target,**opts):
        calls.append(target)
        return dict(status='failed')
    def compare_forbidden(*_):
        raise AssertionError('comparator must not be called')
    result=run_twice('manifest',tmp_path/'sources',tmp_path/'new',
                     checker=ready,single_run=fail,comparator=compare_forbidden)
    assert result['status']=='failed' and result['failed_run']==1 and len(calls)==1


def test_stream_difference_is_not_a_reproducibility_pass(tmp_path):
    result=run_twice('manifest',tmp_path/'sources',tmp_path/'new',
                     checker=ready,single_run=passed,
                     comparator=lambda *_:dict(status='different',stream_mismatches=['thermal']))
    assert result['status']=='failed' and result['runs_completed']==2
    assert result['do_not_consume']


def test_preexisting_output_overlap_and_invalid_timeout_blocked(tmp_path):
    source=tmp_path/'sources';source.mkdir()
    for out in (source,source/'new',tmp_path):
        try:run_twice('manifest',source,out,checker=lambda _:ready(None))
        except ValueError:pass
        else:raise AssertionError('bad output accepted')
    for timeout in (0,1801,True,1.2):
        try:run_twice('manifest',source,tmp_path/'new',timeout=timeout)
        except ValueError:pass
        else:raise AssertionError('bad timeout accepted')


def test_blocked_run_reports_only_safe_environment_issues(tmp_path):
    """Engineering operator sees missing package, not private file paths."""
    def blocked(_):
        return dict(status='blocked', do_not_consume=True, issues=[
            'dependency_mismatch:pyarrow', 'unsupported_python_version',
            '/private/car_001/diagnostic_events.jsonl',
            'dependency_mismatch:pyarrow'])
    result=run_twice('manifest',tmp_path/'sources',tmp_path/'new',checker=blocked,
                     single_run=lambda *_a,**_kw: (_ for _ in ()).throw(
                         AssertionError('frozen models must not execute')))
    assert result['status']=='blocked'
    assert result['issues']==['dependency_mismatch:pyarrow',
                              'unsupported_python_version']
    assert result['g5_full_acceptance'] is False
    assert not (tmp_path/'new').exists()


def test_invalid_preflight_attestation_is_not_treated_as_ready(tmp_path):
    report=run_twice('manifest',tmp_path/'sources',tmp_path/'new',
                     checker=lambda _:{'status':'ready', 'issues': []},
                     single_run=lambda *_a,**_kw: (_ for _ in ()).throw(
                         AssertionError('no source execution')))
    assert report['status']=='blocked'
    assert report['issues']==['invalid_preflight_attestation']
    assert not (tmp_path/'new').exists()
