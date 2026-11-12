"""Read-only demo assembly: correct scope, provenance and fail-closed behavior."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from healthcar.component_results import adapt_result
from scripts.build_research_demo import COMPONENT_STREAMS, REQUIRED_STEPS, RUNTIME_TASKS

FIXTURE = json.loads((ROOT / 'tests/fixtures/component_events.json').read_text())['records']


def build_runner(tmp_path):
    runner = tmp_path / 'run'
    runner.mkdir()
    checkpoint = dict(status='passed', fully_integrated=False,
                      ev_component_acceptance_changed=False,
                      steps=[dict(name=name, status='passed', exit_code=0) for name in REQUIRED_STEPS],
                      packages={name: dict(file=f'{name}.zip', sha256='a' * 64)
                                for name in COMPONENT_STREAMS})
    (runner / 'summary.json').write_text(json.dumps(checkpoint))
    for component, filename in COMPONENT_STREAMS.items():
        rows = [adapt_result(row['event']) for row in FIXTURE
                if row['event']['component'] == component and row['event']['task'] in RUNTIME_TASKS[component]]
        assert rows, component
        (runner / filename).write_text(''.join(json.dumps(row) + '\n' for row in rows))
    record_stream_digests(runner)
    return runner


def record_stream_digests(runner):
    summary_path = runner / 'summary.json'
    summary = json.loads(summary_path.read_text())
    summary['runtime_stream_sha256'] = {
        component: hashlib.sha256((runner / filename).read_bytes()).hexdigest()
        for component, filename in COMPONENT_STREAMS.items()
    }
    summary_path.write_text(json.dumps(summary))


def run_demo(runner, output):
    return subprocess.run([sys.executable, str(ROOT / 'scripts/build_research_demo.py'),
                           '--runner-dir', str(runner), '--output-dir', str(output)],
                          capture_output=True, text=True)


def test_five_component_demo_keeps_independent_sources_and_provenance(tmp_path):
    runner = build_runner(tmp_path)
    output = tmp_path / 'demo'
    result = run_demo(runner, output)
    assert result.returncode == 0, result.stderr
    report = json.loads((output / 'summary.json').read_text())
    assert report['status'] == 'research_demo_ready'
    assert report['fully_integrated'] is False
    assert report['ev_component_acceptance_changed'] is False
    assert len(report['verified_steps']) == 12
    assert set(report['components']) == set(COMPONENT_STREAMS)
    for component, data in report['components'].items():
        assert len(data['sha256']) == 64
        assert data['records'] > 0
        assert data['source_lanes'] > 0
        assert all(e['identity']['component'] == component for e in data['examples'])
    md = (output / 'README.md').read_text()
    assert 'not one connected EV' in md
    assert 'Full-vehicle G5 integration' in md
    assert 'technical termination' in md
    assert 'Source lanes' in md
    assert not (runner / 'README.md').exists()


def test_reject_incomplete_runner_checkpoint(tmp_path):
    runner = build_runner(tmp_path)
    path = runner / 'summary.json'
    checkpoint = json.loads(path.read_text())
    checkpoint['steps'] = checkpoint['steps'][:-1]
    path.write_text(json.dumps(checkpoint))
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert '12-step' in result.stderr
    assert not (tmp_path / 'demo').exists()


def test_reject_failing_step(tmp_path):
    runner = build_runner(tmp_path)
    path = runner / 'summary.json'
    checkpoint = json.loads(path.read_text())
    checkpoint['steps'][9]['status'] = 'failed'
    path.write_text(json.dumps(checkpoint))
    assert run_demo(runner, tmp_path / 'demo').returncode == 1


def test_reject_cross_component_record(tmp_path):
    runner = build_runner(tmp_path)
    battery = runner / COMPONENT_STREAMS['battery']
    motor = (runner / COMPONENT_STREAMS['motor']).read_text().splitlines()[0]
    battery.write_text(battery.read_text() + motor + '\n')
    record_stream_digests(runner)
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'task/component' in result.stderr


def test_reject_lab_soh_in_road_battery_runtime(tmp_path):
    runner = build_runner(tmp_path)
    battery = runner / COMPONENT_STREAMS['battery']
    lab = next(row['event'] for row in FIXTURE if row['event']['task'] == 'lab_soh_forecast')
    battery.write_text(battery.read_text() + json.dumps(adapt_result(lab)) + '\n')
    record_stream_digests(runner)
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'unsupported task for this runtime stream' in result.stderr


def test_reject_unavailable_with_fake_prediction_or_notification(tmp_path):
    runner = build_runner(tmp_path)
    battery = runner / COMPONENT_STREAMS['battery']
    rows = [json.loads(line) for line in battery.read_text().splitlines()]
    missing = next((r for r in rows if r['status'] == 'unavailable'), None)
    if missing is None:
        pytest.skip('This source fixture has no unavailable Battery record')
    missing['prediction']['value'] = 0.
    battery.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    record_stream_digests(runner)
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'unavailable output' in result.stderr


def test_reject_incomplete_partial_stream(tmp_path):
    runner = build_runner(tmp_path)
    path = runner / COMPONENT_STREAMS['charging']
    path.with_suffix(path.suffix + '.partial').write_text('interrupted')
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'interrupted' in result.stderr


def test_refuse_output_inside_runner_and_existing_directory(tmp_path):
    runner = build_runner(tmp_path)
    assert run_demo(runner, runner / 'demo').returncode != 0
    output = tmp_path / 'demo'
    output.mkdir()
    result = run_demo(runner, output)
    assert result.returncode != 0
    assert list(output.iterdir()) == []


def test_reject_runtime_stream_changed_after_checkpoint(tmp_path):
    runner = build_runner(tmp_path)
    path = runner / COMPONENT_STREAMS['battery']
    path.write_bytes(path.read_bytes().replace(b'"research_only"', b'"research_only" ', 1))
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'runtime output changed since successful checkpoint' in result.stderr
    assert not (tmp_path / 'demo').exists()


def test_reject_checkpoint_missing_digest_manifest(tmp_path):
    runner = build_runner(tmp_path)
    path = runner / 'summary.json'
    checkpoint = json.loads(path.read_text())
    checkpoint.pop('runtime_stream_sha256')
    path.write_text(json.dumps(checkpoint))
    result = run_demo(runner, tmp_path / 'demo')
    assert result.returncode == 1
    assert 'runtime stream digest manifest' in result.stderr
    assert not (tmp_path / 'demo').exists()
