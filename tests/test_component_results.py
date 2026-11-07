"""Semantics and failure behavior using unmodified source-event fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from healthcar.component_results import adapt_result, unavailable_result, ResultInputError, TASKS

RECORDS = [row['event'] for row in json.loads((Path(__file__).parent / 'fixtures/component_events.json').read_text())['records']]


def source(task, available=True):
    return deepcopy(next(e for e in RECORDS if e['task'] == task and (e['estimate'] is not None) == available))


@pytest.mark.parametrize('event', RECORDS, ids=[e['task'] + ('_unavailable' if e['estimate'] is None else '_available') for e in RECORDS])
def test_preserve_recorded_results_and_source_identity(event):
    before = deepcopy(event)
    result = adapt_result(event)
    assert event == before
    assert result['prediction']['value'] == event['estimate']
    assert result['prediction']['interval'] == event['interval']
    assert result['observation']['value'] == event['observed']
    assert result['identity']['asset_id'] == event['asset_id']
    assert result['identity']['source_id'] == event['source_id']
    assert result['timing']['time_basis'] == event['time_basis']
    assert result['decision']['recommendation'] == event['recommendation']
    assert result['physical_failure_probability'] is None
    assert result['scope']['fully_integrated'] is False
    if event['estimate'] is None:
        assert result['status'] == 'unavailable'
        assert result['event_probability'] is None
        assert not result['decision']['notification']
    else:
        assert result['status'] == 'available'
    json.dumps(result, allow_nan=False)


def test_lab_soh_observation_is_current_capacity_not_future_truth():
    event = source('lab_soh_forecast')
    result = adapt_result(event)
    assert result['observation']['role'] == 'measurement_at_forecast_origin'
    assert result['observation']['measured_at'] == event['as_of']
    assert result['prediction']['horizon'] > 0
    assert result['prediction']['kind'] == 'future_indicator'


def test_charging_probability_is_defined_session_event_not_component_failure():
    event = source('session_technical_termination_risk')
    result = adapt_result(event)
    assert result['event_probability']['value'] == event['estimate']
    assert result['event_probability']['definition'] == event['probability_definition']
    assert result['physical_failure_probability'] is None
    assert result['observation']['value'] is None


@pytest.mark.parametrize('task', list(TASKS))
def test_missing_inputs_never_become_healthy_or_zero_risk(task):
    result = unavailable_result(task=task, asset_id='fixture_asset', source_id='fixture_source',
                               evidence_domain='input handling test, not a measurement', horizon=TASKS[task].horizons[0])
    assert result['status'] == 'unavailable' and result['unavailable_reason'] == 'missing_input'
    assert result['observation']['value'] is None and result['prediction']['value'] is None
    assert result['prediction']['interval'] is None and result['event_probability'] is None
    assert result['timing']['as_of'] is None and result['model']['name'] is None
    assert result['decision']['review'] is False and result['decision']['notification'] is False
    assert result['decision']['recommendation']


@pytest.mark.parametrize('patch', [
    {'estimate': float('nan')}, {'estimate': True}, {'as_of': float('inf')}, {'as_of': True},
    {'review': 'false'}, {'review': False, 'notification': True}, {'unit': 'kWh'},
    {'component': 'motor'}, {'horizon': 10}, {'horizon': True}, {'asset_type': 'laboratory_cell'},
    {'evidence_domain': ''}, {'recommendation': ''}, {'data_quality': 'unknown'},
    {'interval': {'lower': 5., 'upper': 1.}}, {'fault_probability': .99},
    {'model': None}, {'task': 'unknown_task'}, {'estimate': None}, {'future_truth': 123.},
])
def test_reject_semantically_invalid_records(patch):
    event = source('voltage_monitoring')
    event.update(patch)
    with pytest.raises(ResultInputError):
        adapt_result(event)


@pytest.mark.parametrize('task', ['future_vibration_indicator', 'future_vce_indicator',
    'coolant_inlet_temperature_forecast', 'charging_current_response_expectation', 'session_technical_termination_risk'])
def test_future_observations_cannot_leak_into_issued_predictions(task):
    event = source(task)
    event['observed'] = 123.
    with pytest.raises(ResultInputError, match='observed target'):
        adapt_result(event)


def test_unavailable_cannot_carry_alert_or_prediction():
    event = source('voltage_monitoring', available=False)
    event['estimate'] = 0.
    with pytest.raises(ResultInputError, match='contains a prediction'):
        adapt_result(event)
    event['estimate'] = None
    event.update(review=True, notification=True)
    with pytest.raises(ResultInputError, match='contains an alert'):
        adapt_result(event)


def test_probability_definition_and_values_must_agree():
    event = source('session_technical_termination_risk')
    event['probability_definition'] = 'physical EV failure'
    with pytest.raises(ResultInputError, match='probability definition'):
        adapt_result(event)
    event = source('session_technical_termination_risk')
    event['fault_probability'] = .99
    with pytest.raises(ResultInputError, match='inconsistent'):
        adapt_result(event)


def test_monitoring_preserves_original_forecast_issue_time():
    event = source('coolant_inlet_temperature_monitoring')
    result = adapt_result(event)
    assert result['timing']['forecast_issued_at'] < result['timing']['as_of']
    assert result['prediction']['horizon'] == 0


def test_reject_future_history_and_wrong_target_time():
    event = source('session_technical_termination_risk')
    event['history_latest_end'] = event['as_of']
    with pytest.raises(ResultInputError, match='history must precede'):
        adapt_result(event)
    event = source('coolant_inlet_temperature_forecast')
    event['expected_snapshot_at'] = event['as_of']
    with pytest.raises(ResultInputError, match='horizon'):
        adapt_result(event)


def test_minutes_are_not_interpreted_as_seconds():
    from datetime import datetime, timedelta
    event = source('session_technical_termination_risk')
    now = datetime.fromisoformat(event['as_of'])
    event['expected_snapshot_at'] = (now + timedelta(minutes=30)).isoformat()
    adapt_result(event)
    event['expected_snapshot_at'] = (now + timedelta(seconds=30)).isoformat()
    with pytest.raises(ResultInputError, match='horizon'):
        adapt_result(event)


def test_output_intervals_do_not_alias_input():
    event = source('lab_soh_forecast')
    result = adapt_result(event)
    result['prediction']['interval']['lower'] = -1
    assert event['interval']['lower'] != -1


def test_cli_reports_bad_record_and_keeps_inputs_intact(tmp_path):
    path = tmp_path / 'input.jsonl'
    event = source('voltage_monitoring')
    raw = json.dumps(event) + '\n' + '{bad json}\n'
    path.write_text(raw)
    output = tmp_path / 'adapted'
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/adapt_component_outputs.py'),
        '--input', str(path), '--output-dir', str(output), '--write-events'], capture_output=True, text=True)
    assert result.returncode == 1
    summary = json.loads((output / 'summary.json').read_text())
    assert summary['status'] == 'failed' and 'input.jsonl:2:' in summary['error']
    assert path.read_text() == raw
    assert not list(output.glob('*.adapted.jsonl'))
    assert list(output.glob('*.partial'))
