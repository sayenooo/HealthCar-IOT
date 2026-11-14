import hashlib
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from diagnose_g5_windows import (
    sha256_stream, hash_file, compare_reference, original_zip_for,
    status_for, reference_diagnostics, main,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize('raw,expected', [
    (b'a\r\nb\r\n', b'a\nb\n'),
    (b'\r\n', b'\n'),
    (b'a\r', b'a\r'),
    (b'a\nb', b'a\nb'),
])
def test_crlf_normalization(raw, expected):
    assert sha256_stream(io.BytesIO(raw), normalize_crlf=True) == digest(expected)


def test_crlf_at_stream_block_boundary(monkeypatch):
    import diagnose_g5_windows as target
    monkeypatch.setattr(target, 'BLOCK', 4)
    assert target.sha256_stream(io.BytesIO(b'abc\r\nzz\r\n'), normalize_crlf=True) == digest(b'abc\nzz\n')


def test_status_partial_not_accepted(tmp_path):
    root = tmp_path / 'g5_007'
    work = root / 'original_run_1' / 'component_run'
    work.mkdir(parents=True)
    (root / 'two_run_summary.json').write_text(json.dumps({'status':'failed','runs_completed':0,'failed_run':1}))
    (root / 'original_run_1' / 'summary.json').write_text(json.dumps({
        'status': 'failed', 'stage': 'component_execution',
        'error': 'original five-component verifier returned nonzero; see local log',
        'component_runner_exit_code': 1, 'do_not_consume': True}))
    (work / 'summary.json').write_text(json.dumps({'status':'failed','steps':[
        {'name':'thermal','status':'passed','exit_code':0},
        {'name':'thermal_runtime','status':'failed','exit_code':1,
         'log': 'C:/private/logs/thermal_runtime.log', 'wall_seconds': 21.5},
        {'name':'charging_monitoring','status':'blocked','exit_code':None},
    ]}))
    got = status_for(root)
    assert got['runs'][0]['component']['first_non_passed_step']['name'] == 'thermal_runtime'
    assert got['runs'][0]['component']['first_non_passed_step']['log_file'] == 'component_run/logs/thermal_runtime.log'
    assert got['runs'][0]['component']['steps_completed'] == 1
    assert got['runs'][0]['component']['steps_total'] == 3
    assert got['runs'][0]['scenario']['component_runner_exit_code'] == 1
    assert 'verifier returned nonzero' in got['runs'][0]['scenario']['error']
    assert got['runs'][1]['status'] == 'not_found'
    assert got['g5_g6_acceptance_not_inferred']
    assert got['two_run_summary']['runs_completed'] == 0


def create_test_zip(tmp_path, bytes_):
    source = tmp_path / 'originals'
    source.mkdir()
    z = source / 'a.zip'
    with ZipFile(z, 'w') as f:
        f.writestr('HealthCar_Thermal/results/healthcar_common_results.jsonl', bytes_)
    registry = {'thermal':{'sha256':hash_file(z),'archive_root':'HealthCar_Thermal'}}
    return source, z, registry


@pytest.mark.parametrize('modified,expected', [
    (b'{"a": 1}\n{"b": 2}\n', 'byte_identical'),
    (b'{"a": 1}\r\n{"b": 2}\r\n', 'newline_only_difference'),
    (b'{"a": 2}\r\n{"b": 2}\r\n', 'content_difference'),
])
def test_reference_strict_comparison(tmp_path, modified, expected):
    original = b'{"a": 1}\n{"b": 2}\n'
    source, archive, reg = create_test_zip(tmp_path, original)
    run = tmp_path / 'g5' / 'original_run_1'
    p = run/'component_run/packages/HealthCar_Thermal/results/healthcar_common_results.jsonl'
    p.parent.mkdir(parents=True)
    p.write_bytes(modified)
    got = compare_reference(run,archive,'HealthCar_Thermal','thermal','results/healthcar_common_results.jsonl')
    assert got['status'] == expected
    assert got['no_repair_performed']
    assert p.read_bytes() == modified
    assert original_zip_for('thermal', source, reg) == archive


def test_wrong_archive_rejected(tmp_path):
    source, archive, registry = create_test_zip(tmp_path, b'original\n')
    registry['thermal']['sha256'] = '0' * 64
    with pytest.raises(ValueError, match='SHA-256'):
        original_zip_for('thermal', source, registry)


def test_symlink_output_rejected(tmp_path):
    target = tmp_path/'real'
    target.mkdir()
    link = tmp_path/'link'
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks not supported here')
    with pytest.raises(ValueError, match='unsafe'):
        status_for(link)


def test_commandline_missing_output_nonzero(tmp_path,capsys):
    code = main(['--output-root',str(tmp_path/'missing')])
    assert code == 2
    assert 'diagnostic_failed' in capsys.readouterr().out


def test_completed_steps_with_integrity_error_still_failed(tmp_path):
    root = tmp_path / 'runs'
    component = root / 'original_run_1' / 'component_run'
    component.mkdir(parents=True)
    (component / 'summary.json').write_text(json.dumps({
        'status': 'failed',
        'steps': [{'name': 'result_adapter', 'status': 'passed', 'exit_code': 0}],
        'runtime_stream_integrity_error': 'result stream bytes differ'
    }))
    report = status_for(root)['runs'][0]['component']
    assert report['status'] == 'failed'
    assert report['first_non_passed_step'] is None
    assert report['runtime_stream_integrity_error'] == 'result stream bytes differ'
    assert report['steps_completed'] == report['steps_total'] == 1


def test_symlinked_extracted_parent_rejected(tmp_path):
    original = b'{"safe": true}\n'
    _, archive, _ = create_test_zip(tmp_path, original)
    run = tmp_path / 'g5' / 'original_run_1'
    package_parent = run / 'component_run' / 'packages'
    package_parent.mkdir(parents=True)
    outside = tmp_path / 'other'
    (outside / 'results').mkdir(parents=True)
    (outside / 'results' / 'healthcar_common_results.jsonl').write_bytes(original)
    link = package_parent / 'HealthCar_Thermal'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks not supported here')
    with pytest.raises(ValueError, match='unsafe extracted reference path'):
        compare_reference(run, archive, 'HealthCar_Thermal', 'thermal',
                          'results/healthcar_common_results.jsonl')


def test_symlinked_run_rejected(tmp_path):
    original = b'{"safe": true}\n'
    _, archive, _ = create_test_zip(tmp_path, original)
    outside = tmp_path / 'other_run'
    (outside / 'component_run' / 'packages' / 'HealthCar_Thermal' / 'results').mkdir(parents=True)
    (outside / 'component_run' / 'packages' / 'HealthCar_Thermal' / 'results' /
     'healthcar_common_results.jsonl').write_bytes(original)
    link = tmp_path / 'run_link'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks not supported here')
    with pytest.raises(ValueError, match='unsafe run directory'):
        compare_reference(link, archive, 'HealthCar_Thermal', 'thermal',
                          'results/healthcar_common_results.jsonl')


def test_symlinked_component_run_summary_rejected(tmp_path):
    root = tmp_path / 'g5'
    run = root / 'original_run_1'
    run.mkdir(parents=True)
    outside = tmp_path / 'other_component_run'
    outside.mkdir()
    (outside / 'summary.json').write_text(json.dumps({'status': 'passed', 'steps': []}))
    link = run / 'component_run'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks not supported here')
    with pytest.raises(ValueError, match='unsafe component run directory'):
        status_for(root)


def test_007_charging_runtime_failure_is_not_masked(tmp_path):
    """Regression fixture for the historical Windows _007 failure shape."""
    root = tmp_path / 'HealthCar_g5_two_runs_007'
    component = root / 'original_run_1' / 'component_run'
    component.mkdir(parents=True)
    passed = ['battery', 'motor', 'motor_runtime', 'inverter',
              'inverter_runtime', 'thermal', 'thermal_runtime',
              'charging_monitoring', 'charging_session_risk']
    steps = [{'name': name, 'status': 'passed', 'exit_code': 0} for name in passed]
    steps.extend([
        {'name': 'charging_runtime', 'status': 'failed', 'exit_code': 1,
         'log': 'private/local/path/charging_runtime.log'},
        {'name': 'interface', 'status': 'blocked', 'exit_code': None},
        {'name': 'result_adapter', 'status': 'blocked', 'exit_code': None},
    ])
    (component / 'summary.json').write_text(
        json.dumps({'status': 'failed', 'steps': steps}))
    (root / 'two_run_summary.json').write_text(
        json.dumps({'status': 'failed', 'runs_completed': 0,
                    'failed_run': 1, 'do_not_consume': True}))
    report = status_for(root)
    assert report['runs'][0]['component']['steps_total'] == 12
    assert report['runs'][0]['component']['steps_completed'] == 9
    assert report['runs'][0]['component']['first_non_passed_step']['name'] == 'charging_runtime'
    assert report['runs'][0]['component']['first_non_passed_step']['log_file'] == (
        'component_run/logs/charging_runtime.log')
    assert report['two_run_summary']['runs_completed'] == 0
    assert report['g5_g6_acceptance_not_inferred'] is True
