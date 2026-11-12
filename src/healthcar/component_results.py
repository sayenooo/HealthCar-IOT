"""Task-aware result adapter for the existing, separately scoped research streams.

No inference, interpolation, clock conversion or physical-asset merging occurs
here. Malformed/unknown records raise ResultInputError; unavailable measurements
produce an explicit unavailable result rather than a healthy/zero-risk value.
"""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
import math
from typing import Mapping


SCHEMA_VERSION = 'healthcar.component_result.v1'
REQUIRED = set('asset_id source_id asset_type component task time_basis as_of target horizon horizon_unit observed estimate unit interval data_quality model model_version review notification recommendation evidence_domain fault_probability'.split())
EXTENSIONS = {'forecast_issued_at', 'expected_snapshot_at', 'history_latest_end', 'probability_definition'}
UNAVAILABLE = frozenset(('warmup', 'insufficient_data', 'insufficient_valid_history',
    'missing_input', 'invalid_data', 'invalid_input', 'invalid_time', 'non_increasing_time',
    'missing_or_nonfinite', 'missing_or_invalid_input', 'stale_or_future_context',
    'no_supported_waveform_region', 'wrong_physical_device_for_fold', 'source_mismatch', 'stale_or_future_input'))


class ResultInputError(ValueError):
    """An event cannot be interpreted under the declared research task."""


@dataclass(frozen=True)
class TaskSpec:
    component: str
    target: str
    unit: str
    horizons: tuple
    horizon_unit: str
    time_basis: str
    asset_type: str
    kind: str
    observation_role: str
    valid_quality: str


TASKS = {
    'voltage_monitoring': TaskSpec('battery', 'mean_pack_voltage_completed_10s', 'V', (0,), 'seconds',
        'trip_elapsed_seconds', 'road_ev', 'current_expectation', 'current_measurement', 'valid'),
    'lab_soh_forecast': TaskSpec('battery', 'relative_capacity_soh', 'SOH_percent', (1, 5, 10), 'recorded_cycles',
        'recorded_discharge_cycle', 'laboratory_cell', 'future_indicator', 'measurement_at_forecast_origin', 'valid_secondary_capacity_measurement'),
    'bearing_condition_monitoring': TaskSpec('motor', 'documented_bearing_state', 'state_label', (0,), 'seconds',
        'source_measurement_datetime', 'laboratory_drive_bearing', 'current_classification', 'not_provided', 'valid_completed_4s_record'),
    'future_vibration_indicator': TaskSpec('motor', 'horizontal_centered_vibration_rms', 'source_acceleration_RMS', (300,), 'seconds',
        'test_elapsed_seconds', 'laboratory_drive_bearing', 'future_indicator', 'not_provided', 'valid_observed_vibration_history'),
    'conditional_vce_monitoring': TaskSpec('inverter', 'on_region_vce_median', 'V_source_recorded', (0,), 'seconds',
        'session_elapsed_seconds', 'laboratory_power_semiconductor', 'current_expectation', 'current_measurement', 'valid_pre_audited_capture'),
    'future_vce_indicator': TaskSpec('inverter', 'on_region_vce_median', 'V_source_recorded', (60,), 'seconds',
        'session_elapsed_seconds', 'laboratory_power_semiconductor', 'future_indicator', 'not_provided', 'valid_pre_audited_capture'),
    'coolant_inlet_temperature_monitoring': TaskSpec('thermal', 'coolant_temp_inverter_inlet', 'degC', (0,), 'seconds',
        'source_timestamp_timezone_unspecified', 'road_ev', 'current_expectation', 'current_measurement', 'valid'),
    'coolant_inlet_temperature_forecast': TaskSpec('thermal', 'coolant_temp_inverter_inlet', 'degC', (30, 60, 120), 'seconds',
        'source_timestamp_timezone_unspecified', 'road_ev', 'future_indicator', 'not_provided', 'valid'),
    'charging_current_response_monitoring': TaskSpec('charging', 'signed_battery_current', 'A', (0,), 'seconds',
        'seconds_since_individual_recording_start', 'controlled_charging_test_recording', 'current_expectation', 'current_measurement', 'valid_released_file_snapshot'),
    'charging_current_response_expectation': TaskSpec('charging', 'signed_battery_current', 'A', (.1,), 'seconds',
        'seconds_since_individual_recording_start', 'controlled_charging_test_recording', 'future_indicator', 'not_provided', 'valid_released_file_snapshot'),
    'session_technical_termination_risk': TaskSpec('charging', 'reported_technical_fault_coded_session_termination', 'probability', (30,), 'minutes',
        'source_local_timestamp_timezone_unconfirmed', 'reported_charging_post_identifier', 'event_probability', 'not_provided', 'retrospective_asof_history_valid_end_code_latency_assumed'),
}


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _finite_tree(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(_finite_tree(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(_finite_tree(v) for v in value)
    return True


def _require(condition, message):
    if not condition:
        raise ResultInputError(message)


def _clock(value, spec):
    if spec.time_basis in {'trip_elapsed_seconds', 'recorded_discharge_cycle',
                           'test_elapsed_seconds', 'session_elapsed_seconds',
                           'seconds_since_individual_recording_start'}:
        _require(_number(value) and value >= 0, 'invalid numeric source clock')
        if spec.time_basis == 'recorded_discharge_cycle':
            _require(float(value).is_integer(), 'noninteger cycle index')
        return value
    _require(isinstance(value, str), 'invalid timestamp type')
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ResultInputError('invalid source timestamp') from exc
    # These source clocks have no confirmed timezone; never invent one.
    _require(parsed.tzinfo is None, 'timezone supplied for an unconfirmed source clock')
    return parsed


def adapt_result(event: Mapping) -> dict:
    """Normalize a supported legacy event without changing its numerical values."""
    _require(isinstance(event, Mapping), 'event must be a mapping')
    _require(REQUIRED.issubset(event), 'missing common event fields')
    _require(not (set(event) - REQUIRED - EXTENSIONS), 'unknown event fields')
    _require(_finite_tree(dict(event)), 'nonfinite event value')
    task = event['task']
    _require(isinstance(task, str) and task in TASKS, 'unsupported task')
    spec = TASKS[task]
    for field in ('component', 'target', 'unit', 'horizon_unit', 'time_basis', 'asset_type'):
        _require(event[field] == getattr(spec, field), 'task mismatch: ' + field)
    for field in ('asset_id', 'source_id', 'evidence_domain', 'recommendation'):
        _require(isinstance(event[field], str) and bool(event[field].strip()), 'missing ' + field)
    _require(_number(event['horizon']) and event['horizon'] in spec.horizons, 'unsupported horizon')
    quality = event['data_quality']
    _require(isinstance(quality, str), 'invalid quality status')
    available = quality == spec.valid_quality
    _require(available or quality in UNAVAILABLE, 'unsupported quality status')
    _require(all(type(event[k]) is bool for k in ('review', 'notification')), 'nonboolean decision flags')
    _require(not event['notification'] or event['review'], 'notification without review')
    _require(all(event[k] is None or isinstance(event[k], str) and bool(event[k].strip())
                 for k in ('model', 'model_version')), 'invalid model identity')
    if available:
        _require(event['estimate'] is not None, 'valid quality without estimate')
        _require(all(isinstance(event[k], str) and event[k].strip() for k in ('model', 'model_version')), 'missing model identity')
    else:
        _require(event['estimate'] is None and event['interval'] is None and event['fault_probability'] is None,
                 'unavailable record contains a prediction')
        _require(not event['review'] and not event['notification'], 'unavailable record contains an alert')
    now = None if event['as_of'] is None and not available else _clock(event['as_of'], spec)
    issue = event.get('forecast_issued_at', event['as_of'])
    if issue is not None:
        issued = _clock(issue, spec)
        _require(now is not None and issued <= now, 'forecast issue time is after assessment')
        if event['horizon'] > 0:
            _require(issued == now, 'future forecast must be issued at as_of')
    snapshot = event.get('expected_snapshot_at')
    if snapshot is not None:
        stamp = _clock(snapshot, spec)
        _require(now is not None, 'target time without source clock')
        delta = (stamp - now).total_seconds() if isinstance(now, datetime) else stamp - now
        expected_delta = event['horizon'] * (60 if spec.horizon_unit == 'minutes' else 1)
        _require(math.isclose(delta, expected_delta, rel_tol=0, abs_tol=1e-7), 'target timestamp disagrees with horizon')
    history = event.get('history_latest_end')
    if history is not None:
        _require(spec.kind == 'event_probability' and now is not None and _clock(history, spec) < now,
                 'history must precede session issue time')
    observed = event['observed']
    if spec.observation_role == 'not_provided':
        _require(observed is None, 'unexpected observed target in issued result')
    else:
        _require(observed is None or _number(observed), 'invalid measured value')
        _require(not available or observed is not None, 'available result lacks current measurement')
    value = event['estimate']
    if available:
        if spec.kind == 'current_classification':
            _require(value in ('healthy_state', 'damaged_state'), 'unsupported state label')
        else:
            _require(_number(value), 'invalid numeric estimate')
    interval = event['interval']
    if interval is not None:
        _require(isinstance(interval, dict), 'invalid interval')
        lower, upper = interval.get('lower'), interval.get('upper')
        _require(_number(lower) and _number(upper) and lower <= upper, 'invalid interval bounds')
        _require(spec.kind not in ('current_classification', 'event_probability'), 'unsupported interval semantics')
    risk = None
    if spec.kind == 'event_probability' and available:
        definition = event.get('probability_definition')
        _require(definition == 'reported technical session termination within 30 min, not physical component failure',
                 'unrecognized event probability definition')
        _require(0 <= value <= 1 and _number(event['fault_probability']) and event['fault_probability'] == value,
                 'inconsistent event probability')
        risk = dict(value=value, definition=definition)
    else:
        _require(event['fault_probability'] is None, 'unsupported physical failure probability')
        _require('probability_definition' not in event, 'probability definition on a non-probability result')
    return dict(schema_version=SCHEMA_VERSION, task=task,
        status='available' if available else 'unavailable', unavailable_reason=None if available else quality,
        identity={k: event[k] for k in ('component', 'asset_id', 'source_id', 'asset_type', 'evidence_domain')},
        timing=dict(as_of=event['as_of'], time_basis=spec.time_basis, forecast_issued_at=issue,
                    expected_snapshot_at=snapshot, history_latest_end=history),
        observation=dict(value=observed, unit=spec.unit, role=spec.observation_role,
                         measured_at=event['as_of'] if observed is not None else None),
        prediction=dict(value=value, kind=spec.kind, target=spec.target, unit=spec.unit,
                        horizon=event['horizon'], horizon_unit=spec.horizon_unit, interval=deepcopy(interval)),
        event_probability=risk, physical_failure_probability=None,
        decision={k: event[k] for k in ('review', 'notification', 'recommendation')},
        model=dict(name=event['model'], version=event['model_version']), data_quality=quality,
        scope=dict(evidence='research_only', fully_integrated=False, ev_component_acceptance_changed=False))


def unavailable_result(*, task, asset_id, source_id, evidence_domain, horizon,
                       reason='missing_input', as_of=None) -> dict:
    """Build an explicit no-prediction response for a known task and source identity.

The caller supplies the source's original clock if known; None means unknown.
No fitted model, measured value, prediction, probability or healthy state is made up.
"""
    _require(isinstance(task, str) and task in TASKS, 'unsupported task')
    _require(reason in UNAVAILABLE, 'unsupported unavailable reason')
    spec = TASKS[task]
    event = {field: getattr(spec, field) for field in ('component', 'target', 'unit', 'horizon_unit', 'time_basis', 'asset_type')}
    event.update(task=task, asset_id=asset_id, source_id=source_id, evidence_domain=evidence_domain,
                 horizon=horizon, as_of=as_of, observed=None, estimate=None, interval=None,
                 data_quality=reason, model=None, model_version=None, review=False, notification=False,
                 recommendation='Недостаточно корректных данных для оценки. Восстановите необходимые измерения; состояние компонента не определено.',
                 fault_probability=None)
    return adapt_result(event)
