"""Causal Thermal inference: source identity, freshness, episodes and rollback."""
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'components/thermal/scripts')]
from thermal_runtime import (ThermalSessionRuntime, ThermalInferenceError,
                             CFG, FEATURES, HORIZONS, SIGNALS)


def bundles(asset='CUP2', name='persistence'):
    return {h: dict(test_asset=asset, horizon_s=h, name=name, model=None,
        features=list(FEATURES), q90=.5, threshold=.1, model_version='thermal-v1',
        source_commit=CFG['commit'], domain='TUM_CUPRA_Born_observed_coolant_inverter_inlet')
        for h in HORIZONS}


def runtime(session='CUP2_00343', models=None):
    asset = session.split('_')[0]
    return ThermalSessionRuntime(asset_id=asset, session_id=session,
                                 bundles=models or bundles(asset))


def row(r, i=0, temp=20.):
    t = r.start + pd.Timedelta(seconds=10*i)
    d = dict(asset_id=r.asset_id, session_id=r.session_id, time=t,
             temp=temp, stator=25., speed=30., ambient=10., aux=500.)
    for name in SIGNALS:
        d[name+'_age_s'] = 0.
        d[name+'_source_time'] = t
    return d


def state(r):
    return deepcopy((r._features.history, r._features.session, r._features.last,
                     r._pending, r._episode))


def warm(r):
    for i in range(4): result = r.step(row(r, i))
    return result


def test_monitoring_assesses_previous_issue_and_forecasts_are_future_only():
    r = runtime()
    for i in range(3):
        result = r.step(row(r, i))
        assert result['input_quality'] == 'warmup'
        assert all(x['status'] == 'unavailable' for x in result['forecasts'].values())
    result = r.step(row(r, 3))
    assert result['monitoring']['status'] == 'unavailable'
    for h, f in result['forecasts'].items():
        assert f['status'] == 'available' and f['prediction']['horizon'] == h
        assert f['observation']['value'] is None
        assert f['prediction']['value'] == 20.
        assert f['physical_failure_probability'] is None
    current = r.step(row(r, 4, 23.))
    m = current['monitoring']
    assert m['observation']['value'] == 23. and m['prediction']['value'] == 20.
    assert m['prediction']['horizon'] == 0
    assert m['timing']['as_of'] == row(r, 4)['time'].isoformat()
    assert current['forecasts'][30]['prediction']['value'] == 23.


def test_trend_uses_private_history_ignores_injected_labels_and_does_not_mutate():
    a, b = runtime(models=bundles(name='linear_trend_30s')), runtime(models=bundles(name='linear_trend_30s'))
    for i in range(5):
        ordinary = row(a, i, 20.+i)
        injected = dict(ordinary, slope=999., truth=999., target_time='2099-01-01',
                        air_delta=999., motor_delta=999., temp_lag3=999.)
        before = deepcopy(injected)
        answer = a.step(injected)
        assert answer == b.step(ordinary) and injected == before
    assert answer['forecasts'][30]['prediction']['value'] == pytest.approx(27.)
    assert len(a._features.history) == 4


def test_interleaved_vehicles_and_segments_do_not_share_history():
    a, b, c = runtime(), runtime('CUP2_00002'), runtime('CUP4_00551')
    warm(a)
    assert b.step(row(b))['input_quality'] == 'warmup'
    assert c.step(row(c))['input_quality'] == 'warmup'
    assert a.step(row(a, 4))['monitoring']['status'] == 'available'
    assert len(b._features.history) == len(c._features.history) == 1


@pytest.mark.parametrize('key', ['asset_id', 'session_id'])
@pytest.mark.parametrize('value', [None, 'OTHER', np.array(['wrong', 'source'])])
def test_wrong_source_leaves_state_unchanged(key, value):
    r = runtime(); warm(r); before = state(r)
    bad = row(r, 4); bad[key] = value
    assert r.step(bad)['input_quality'] == 'source_mismatch'
    assert state(r) == before


@pytest.mark.parametrize('key', list(SIGNALS))
def test_missing_channel_abstains_but_valid_temperature_can_assess_pending(key):
    r = runtime(); warm(r)
    bad = row(r, 4); del bad[key]
    result = r.step(bad)
    assert result['input_quality'] == 'insufficient_data'
    assert all(f['status'] == 'unavailable' for f in result['forecasts'].values())
    assert result['monitoring']['status'] == ('unavailable' if key == 'temp' else 'available')
    next_result = r.step(row(r, 5))
    assert next_result['input_quality'] == ('warmup' if key == 'temp' else 'ok')
    assert next_result['monitoring']['status'] == 'unavailable'


@pytest.mark.parametrize('value', [None, True, np.bool_(True), '20', [20.], np.nan, np.inf, -41., 201.])
def test_invalid_temperature_clears_history(value):
    r = runtime(); warm(r)
    assert r.step(row(r, 4, value))['input_quality'] == 'insufficient_data'
    assert not r._features.history and r._pending is None
    for i in (5, 6, 7): assert r.step(row(r, i))['input_quality'] == 'warmup'
    assert r.step(row(r, 8))['input_quality'] == 'ok'


@pytest.mark.parametrize('key', list(SIGNALS))
@pytest.mark.parametrize('kind', ['stale', 'future', 'age_mismatch', 'no_source_time'])
def test_each_signal_requires_consistent_causal_freshness(key, kind):
    r = runtime(); warm(r); bad = row(r, 4)
    age = SIGNALS[key][2]+1 if kind == 'stale' else -1 if kind == 'future' else 1.
    bad[key+'_age_s'] = age
    bad[key+'_source_time'] = bad['time']-pd.Timedelta(seconds=age)
    if kind == 'age_mismatch': bad[key+'_age_s'] = 0.
    if kind == 'no_source_time': del bad[key+'_source_time']
    result = r.step(bad)
    assert result['input_quality'] == 'stale_or_future_input'
    assert result['monitoring']['status'] == ('unavailable' if key == 'temp' else 'available')


def test_previous_segment_observation_is_rejected_even_if_within_ttl():
    r = runtime(); bad = row(r)
    bad['ambient_source_time'] = r.source_start-pd.Timedelta(milliseconds=1)
    bad['ambient_age_s'] = (bad['time']-bad['ambient_source_time']).total_seconds()
    assert bad['ambient_age_s'] < SIGNALS['ambient'][2]
    assert r.step(bad)['input_quality'] == 'stale_or_future_input'


@pytest.mark.parametrize('value', [None, True, 0, 'clock', pd.NaT, '2026-11-12T00:00:00+00:00'])
def test_invalid_time_resets_history_and_preserves_highwater(value):
    r = runtime(); warm(r); last = r._features.last
    bad = row(r, 4); bad['time'] = value
    assert r.step(bad)['input_quality'] == 'invalid_time'
    assert r._features.last == last and not r._features.history and r._pending is None


@pytest.mark.parametrize('kind', ['offgrid', 'before', 'after', 'duplicate', 'reversed'])
def test_clock_boundaries(kind):
    r = runtime(); warm(r); bad = row(r, 4)
    bad['time'] = {'offgrid':r.start+pd.Timedelta(seconds=41), 'before':r.start-pd.Timedelta(seconds=10),
        'after':r.end+pd.Timedelta(seconds=10), 'duplicate':row(r, 3)['time'], 'reversed':r.start}[kind]
    expected = 'non_increasing_time' if kind in {'duplicate', 'reversed'} else 'invalid_time'
    assert r.step(bad)['input_quality'] == expected
    assert r._features.last == row(r, 3)['time']
    assert r.step(row(r, 4))['input_quality'] == 'warmup'


def test_gap_expires_pending_prediction_and_requires_new_temperature_history():
    r = runtime(); warm(r)
    result = r.step(row(r, 5))
    assert result['monitoring']['status'] == 'unavailable' and result['input_quality'] == 'warmup'
    assert len(r._features.history) == 1


def test_three_excursions_open_two_normal_close_and_gap_resets():
    r = runtime(); warm(r)
    for i in (4, 5): assert not r.step(row(r, i, 20.+i))['monitoring']['decision']['notification']
    assert r.step(row(r, 6, 26.))['monitoring']['decision']['notification']
    assert not r.step(row(r, 7, 27.))['monitoring']['decision']['notification']
    r.step(row(r, 8, 27.)); r.step(row(r, 9, 27.))
    assert not r._episode['active']
    r.step(row(r, 10, 28.)); r.step(row(r, 11, 29.))
    assert r.step(row(r, 12, 30.))['monitoring']['decision']['notification']
    r.step(row(r, 14))
    assert r._episode == dict(streak=0, inside=0, active=False, last=None)


class Model:
    def __init__(self, output): self.output = output
    def predict(self, frame): return self.output


@pytest.mark.parametrize('bad_output', [[np.nan], [np.inf], [1., 2.], [[1.]], []])
def test_model_failure_rolls_back_pending_episode_and_all_forecasts(bad_output):
    bs = bundles(); model = Model([0.]); bs[120].update(name='ridge_delta', model=model)
    r = runtime(models=bs); warm(r)
    r.step(row(r, 4, 24.)); r.step(row(r, 5, 25.)); before = state(r)
    model.output = bad_output
    with pytest.raises(ThermalInferenceError): r.step(row(r, 6, 26.))
    assert state(r) == before
    model.output = [0.]
    assert r.step(row(r, 6, 26.))['monitoring']['decision']['notification']


def test_interval_overflow_rolls_back():
    bs = bundles(); bs[30].update(name='ridge_delta', model=Model([1e308]), q90=1e308)
    r = runtime(models=bs)
    for i in range(3): r.step(row(r, i))
    before = state(r)
    with pytest.raises(ThermalInferenceError): r.step(row(r, 3))
    assert state(r) == before


@pytest.mark.parametrize('key,value', [('q90', True), ('q90', -1), ('q90', np.nan),
    ('threshold', np.inf), ('threshold', -1), ('test_asset', 'CUP5'), ('horizon_s', 30),
    ('features', list(reversed(FEATURES))), ('source_commit', 'wrong'), ('domain', 'wrong')])
def test_invalid_bundle_rejected(key, value):
    bs = bundles(); bs[10][key] = value
    with pytest.raises(ValueError): runtime(models=bs)


def test_unknown_source_missing_horizon_and_missing_regressor_rejected():
    with pytest.raises(ValueError): runtime('CUP2_UNKNOWN')
    bs = bundles(); del bs[10]
    with pytest.raises(ValueError): runtime(models=bs)
    with pytest.raises(ValueError): runtime(models=bundles(name='ridge_delta'))


def test_import_without_results_is_read_only(tmp_path):
    import shutil
    import subprocess
    scripts = tmp_path/'scripts'; scripts.mkdir()
    shutil.copyfile(ROOT/'components/thermal/scripts/run_thermal.py', scripts/'run_thermal.py')
    shutil.copyfile(ROOT/'components/thermal/protocol.json', tmp_path/'protocol.json')
    result = subprocess.run([sys.executable, '-c', 'import run_thermal'], cwd=scripts, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path/'results').exists()
