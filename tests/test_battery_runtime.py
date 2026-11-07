"""Stateful Battery inference: source isolation, missing inputs and chronology."""
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'components/battery/scripts'))
from battery_runtime import BMWVoltageRuntime, BatteryInferenceError, ASSET_ID


def runtime(trip='TripA01', **kwargs):
    return BMWVoltageRuntime(trip_id=trip, bundle=kwargs.get('bundle', {'name': 'persistence'}),
                             thresholds=kwargs.get('thresholds', {'global': 2.}))


def row(time=10, voltage=390., trip='TripA01'):
    return dict(asset_id=ASSET_ID, trip_id=trip, window_end_s=time, current_a=10.,
        soc_pct=70., battery_temp_c=25., ambient_temp_c=20., speed_kmh=30.,
        accel_mps2=0., voltage_v=voltage)


def test_measurement_to_prediction_to_recommendation():
    monitor = runtime()
    first = monitor.step(row())
    assert first['status'] == 'unavailable' and first['unavailable_reason'] == 'warmup'
    assert first['observation']['value'] == 390. and first['prediction']['value'] is None
    second = monitor.step(row(20, 395.))
    assert second['status'] == 'available' and second['prediction']['value'] == 390.
    assert second['decision']['review'] and not second['decision']['notification']
    third = monitor.step(row(30, 400.))
    assert third['decision']['notification'] and third['decision']['recommendation']
    assert third['physical_failure_probability'] is None


def test_interleaved_trips_have_independent_history():
    a, b = runtime(), runtime('TripA03')
    a.step(row())
    b.step(row(10, 350., 'TripA03'))
    assert a.step(row(20, 391.))['prediction']['value'] == 390.
    assert b.step(row(20, 351., 'TripA03'))['prediction']['value'] == 350.


@pytest.mark.parametrize('change', [{'trip_id': 'TripA03'}, {'asset_id': 'other'}, {'trip_id': None}])
def test_wrong_source_does_not_advance_or_reset_bound_stream(change):
    monitor = runtime()
    monitor.step(row())
    wrong = row(1000, 999.)
    wrong.update(change)
    result = monitor.step(wrong)
    assert result['unavailable_reason'] == 'source_mismatch'
    assert result['timing']['as_of'] is None and result['observation']['value'] is None
    assert monitor.step(row(20))['prediction']['value'] == 390.


@pytest.mark.parametrize('time', [None, True, np.bool_(True), '20', float('nan'), float('inf'), -10, 0, 15])
def test_invalid_clocks_abstain_then_require_warmup(time):
    monitor = runtime()
    monitor.step(row())
    result = monitor.step(row(time))
    assert result['unavailable_reason'] == 'invalid_time'
    assert result['prediction']['value'] is None
    assert monitor.step(row(20))['unavailable_reason'] == 'warmup'


@pytest.mark.parametrize('time', [10, 20])
def test_reversed_or_duplicate_clock_preserves_high_water_mark(time):
    monitor = runtime()
    monitor.step(row())
    monitor.step(row(20))
    assert monitor.step(row(time))['unavailable_reason'] == 'non_increasing_time'
    assert monitor.step(row(10))['unavailable_reason'] == 'non_increasing_time'
    assert monitor.step(row(30))['unavailable_reason'] == 'warmup'


@pytest.mark.parametrize('field', ['current_a', 'soc_pct', 'battery_temp_c', 'ambient_temp_c', 'speed_kmh', 'accel_mps2', 'voltage_v'])
def test_missing_channel_consumes_clock_and_clears_history(field):
    monitor = runtime()
    monitor.step(row())
    bad = row(20)
    del bad[field]
    result = monitor.step(bad)
    assert result['unavailable_reason'] == 'missing_or_invalid_input'
    assert not result['decision']['notification']
    assert monitor.step(row(20))['unavailable_reason'] == 'non_increasing_time'
    assert monitor.step(row(30))['unavailable_reason'] == 'warmup'


@pytest.mark.parametrize('value', ['10', True, np.bool_(True), [], None, float('nan'), float('inf')])
def test_invalid_channel_types_never_reach_model(value):
    monitor = runtime()
    bad = row()
    bad['current_a'] = value
    assert monitor.step(bad)['unavailable_reason'] == 'missing_or_invalid_input'


@pytest.mark.parametrize('change', [{'soc_pct': 101}, {'soc_pct': -1}, {'voltage_v': 0}, {'speed_kmh': -1}])
def test_out_of_domain_values_abstain(change):
    monitor = runtime()
    bad = row()
    bad.update(change)
    assert monitor.step(bad)['unavailable_reason'] == 'invalid_data'


def test_gap_clears_history_and_cooldown_survives_invalid_input():
    monitor = runtime()
    monitor.step(row())
    monitor.step(row(20, 400.))
    assert monitor.step(row(30, 410.))['decision']['notification']
    bad = row(40)
    bad['current_a'] = None
    monitor.step(bad)
    assert monitor.step(row(50, 400.))['unavailable_reason'] == 'warmup'
    monitor.step(row(60, 410.))
    assert not monitor.step(row(70, 420.))['decision']['notification']
    assert monitor.step(row(100))['unavailable_reason'] == 'warmup'


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -1, True])
def test_invalid_calibration_rejected_at_construction(bad):
    with pytest.raises(ValueError, match='thresholds'):
        runtime(thresholds={'global': bad})


def test_bad_model_output_rolls_back_time_and_history():
    class Broken:
        def predict(self, frame):
            return np.full(len(frame), np.nan)
    monitor = runtime(bundle={'name': 'context_ridge', 'model': Broken()})
    monitor.step(row())
    with pytest.raises(BatteryInferenceError):
        monitor.step(row(20))
    # Retry the same source time is still attempted, not rejected as a duplicate.
    with pytest.raises(BatteryInferenceError):
        monitor.step(row(20))


def test_step_does_not_mutate_measurements_and_accepts_numpy_scalars():
    monitor = runtime()
    value = row(np.int64(10))
    value['voltage_v'] = np.float64(390.)
    before = deepcopy(value)
    assert monitor.step(value)['unavailable_reason'] == 'warmup'
    assert value == before


def test_caller_supplied_lag_and_future_label_cannot_override_history():
    monitor = runtime()
    monitor.step(row())
    measurement = row(20, 391.)
    measurement.update(previous_voltage_v=999., future_voltage_v=-1000., prediction=0.)
    result = monitor.step(measurement)
    assert result['prediction']['value'] == 390.
    assert result['observation']['value'] == 391.
