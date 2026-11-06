"""Regression checks for missing/malformed streaming measurements; no model training."""
import importlib.util
from pathlib import Path
import sys

import pytest


@pytest.fixture(scope='module')
def monitor_class():
    scripts = Path(__file__).resolve().parents[1] / 'components/battery/scripts'
    spec = importlib.util.spec_from_file_location('battery_stream_under_test', scripts / 'run_battery.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(module)
        yield module.StreamMonitor
    finally:
        sys.path.remove(str(scripts))
        sys.modules.pop(spec.name, None)


def row(time=10):
    return dict(window_end_s=time, current_a=10., soc_pct=70., battery_temp_c=25.,
                ambient_temp_c=20., speed_kmh=30., accel_mps2=0., voltage_v=390.)


@pytest.mark.parametrize('bad_time', [None, float('nan'), float('inf'), -float('inf'), True, 'broken'])
def test_bad_clock_abstains_without_poisoning_clock(monitor_class, bad_time):
    monitor = monitor_class({'name': 'persistence'}, {'global': 2.})
    assert monitor.step(row())['status'] == 'warmup'
    assert monitor.step(row(20))['status'] == 'scored'
    result = monitor.step(row(bad_time))
    assert result == dict(status='insufficient_data', notification=False, review=False)
    assert monitor.last_time == 20
    assert monitor.step(row(30))['status'] == 'warmup'
    assert monitor.step(row(40))['status'] == 'scored'


@pytest.mark.parametrize('field', ['window_end_s', 'current_a'])
def test_missing_measurement_resets_history(monitor_class, field):
    monitor = monitor_class({'name': 'persistence'}, {'global': 2.})
    monitor.step(row())
    invalid = row(20)
    invalid.pop(field)
    assert monitor.step(invalid)['status'] == 'insufficient_data'
    assert monitor.step(row(30))['status'] == 'warmup'


def test_malformed_channel_abstains_and_duplicate_clock_still_rejected(monitor_class):
    monitor = monitor_class({'name': 'persistence'}, {'global': 2.})
    invalid = row()
    invalid['current_a'] = 'broken'
    assert monitor.step(invalid)['status'] == 'insufficient_data'
    assert monitor.step(row(20))['status'] == 'warmup'
    with pytest.raises(ValueError, match='Non-increasing'):
        monitor.step(row(20))
