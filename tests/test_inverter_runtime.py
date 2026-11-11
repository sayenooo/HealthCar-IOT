"""IGBT result boundary: session isolation, causal history and atomic failure."""
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/inverter/scripts')]
from inverter_runtime import (FEATURES_A, FEATURES_B, SOURCES, IGBTSessionRuntime,
                              InverterInferenceError)


def artifact(device='Device2', policy='two_consecutive'):
    role = next(r for r in SOURCES['roles'] if r['test'] == device)
    return dict(fold=role['fold'], roles=dict(role), features_A=list(FEATURES_A), features_B=list(FEATURES_B),
        protocol_sha256=SOURCES['files_sha256']['results/models/execution_protocol.json'],
        episode_policy=policy, q_A=.5, q_B=.2,
        selected_A=dict(name='median', task='A', features=list(FEATURES_A), model=None, constant=1.),
        selected_B=dict(name='persistence', task='B', features=list(FEATURES_B), model=None))


def runtime(index=0, art=None):
    source = SOURCES['sessions'][index]
    return IGBTSessionRuntime(device_id=source['device_id'], session_id=source['session_id'],
                              artifact=art or artifact(source['device_id']))


def row(r, t=0, vce=2.):
    return dict({k: 1. for k in FEATURES_A}, asset_id=r.asset_id, device_id=r.device_id,
        session_id=r.session_id, source_member=r.source_id, epoch=r.start_epoch+t,
        setting_epoch=r.start_epoch+t-1, capture_index=int(t), switching_capture=True, vce_on_median=vce)


def state(r):
    return deepcopy((r._adapter.hist, r._adapter.last, r._adapter.episodes.states, r._seen_captures))


def test_complete_monitoring_and_forecast_contract():
    r = runtime()
    first = r.step(row(r)); second = r.step(row(r, 20)); third = r.step(row(r, 40))
    assert first['A']['status'] == 'available' and first['B']['unavailable_reason'] == 'insufficient_valid_history'
    assert first['A']['observation']['value'] == 2 and first['A']['prediction']['value'] == 1
    assert not first['A']['decision']['notification'] and second['A']['decision']['notification']
    assert third['B']['prediction']['value'] == 2 and third['B']['prediction']['horizon'] == 60
    assert third['B']['observation']['value'] is None and not third['B']['decision']['notification']
    assert third['A']['timing']['as_of'] == third['B']['timing']['as_of'] == 40
    assert third['B']['prediction']['interval']['lower'] == pytest.approx(1.8)


def test_trend_uses_internal_observed_history_and_ignores_future_columns():
    art = artifact(); art['selected_B']['name'] = 'trend'
    r, other = runtime(art=art), runtime(art=art)
    for t, value in [(0, 1.), (20, 2.), (40, 3.)]:
        original = row(r, t, value)
        injected = dict(original, vce_now=999, vce_lag1=999, vce_lag2=999,
                        slope_per_s=999, target_vce_on=999, target_epoch=999)
        before = deepcopy(injected)
        result = r.step(injected)
        assert result == other.step(original) and before == injected
    assert result['B']['prediction']['value'] == pytest.approx(6.)
    assert len(r._adapter.hist[r._key]) == 3


def test_interleaved_sessions_and_devices_have_separate_state():
    a, b, c = runtime(0), runtime(1), runtime(2)
    for t in (0, 20, 40):
        answer = a.step(row(a, t))
        if t == 20:
            assert b.step(row(b))['B']['status'] == 'unavailable'
            assert c.step(row(c))['B']['status'] == 'unavailable'
    assert answer['B']['status'] == 'available'
    assert b.step(row(b, 20))['B']['status'] == 'unavailable'
    assert len(c._adapter.hist[c._key]) == 1


@pytest.mark.parametrize('key', ['asset_id', 'device_id', 'session_id', 'source_member'])
@pytest.mark.parametrize('value', [None, 'OTHER', np.array(['wrong', 'source'])])
def test_wrong_identity_does_not_touch_state(key, value):
    r = runtime(); r.step(row(r)); before = state(r)
    bad = row(r, 20); bad[key] = value
    result = r.step(bad)
    assert all(x['unavailable_reason'] == 'source_mismatch' for x in result.values())
    assert state(r) == before


@pytest.mark.parametrize('key', FEATURES_A + ['vce_on_median', 'setting_epoch'])
def test_each_required_channel_missing_abstains_and_clears_history(key):
    r = runtime(); r.step(row(r)); bad = row(r, 20); del bad[key]
    result = r.step(bad)
    assert all(x['status'] == 'unavailable' and x['prediction']['value'] is None for x in result.values())
    assert all(not x['decision']['notification'] and x['physical_failure_probability'] is None for x in result.values())
    assert r.step(row(r, 40))['B']['status'] == 'unavailable'
    assert r._adapter.last[r._key] == r.start_epoch+40


@pytest.mark.parametrize('value', [None, True, np.bool_(True), '2', [2.], np.nan, np.inf])
def test_bad_numeric_channel_types_abstain(value):
    r = runtime(); bad = row(r); bad['vce_on_median'] = value
    assert r.step(bad)['A']['unavailable_reason'] == 'missing_or_invalid_input'


@pytest.mark.parametrize('value', [None, True, 'clock', np.nan, np.inf, -1])
def test_invalid_clock_clears_history_keeps_highwater(value):
    r = runtime(); r.step(row(r)); bad = row(r, 20); bad['epoch'] = value
    assert r.step(bad)['A']['unavailable_reason'] == 'invalid_time'
    assert r._adapter.last[r._key] == r.start_epoch and not r._adapter.hist


@pytest.mark.parametrize('t', [0, 20])
def test_duplicate_or_reversed_clock_is_not_replayed(t):
    r = runtime(); r.step(row(r)); r.step(row(r, 20))
    assert r.step(row(r, t))['A']['unavailable_reason'] == 'non_increasing_time'
    assert r._adapter.last[r._key] == r.start_epoch+20
    assert r.step(row(r, 40))['B']['status'] == 'unavailable'


@pytest.mark.parametrize('value', [None, True, -1, .5, np.nan, [1]])
def test_invalid_capture_index_abstains(value):
    r = runtime(); bad = row(r); bad['capture_index'] = value
    assert r.step(bad)['A']['unavailable_reason'] == 'missing_or_invalid_input'


def test_repeat_capture_at_new_time_is_rejected():
    r = runtime(); r.step(row(r)); bad = row(r, 20); bad['capture_index'] = 0
    assert r.step(bad)['A']['unavailable_reason'] == 'invalid_data'
    assert r._adapter.last[r._key] == r.start_epoch


@pytest.mark.parametrize('age', [-1, 61])
def test_stale_or_future_settings_abstain(age):
    r = runtime(); r.step(row(r)); bad = row(r, 20); bad['setting_epoch'] = bad['epoch']-age
    assert r.step(bad)['A']['unavailable_reason'] == 'stale_or_future_context'
    assert r._adapter.last[r._key] == bad['epoch'] and not r._adapter.hist


@pytest.mark.parametrize('switching,reason', [(False, 'no_supported_waveform_region'),
    ('True', 'missing_or_invalid_input'), (1, 'missing_or_invalid_input'), (None, 'missing_or_invalid_input')])
def test_waveform_eligibility_requires_a_true_boolean(switching, reason):
    r = runtime(); bad = row(r); bad['switching_capture'] = switching
    assert r.step(bad)['B']['unavailable_reason'] == reason


def test_gap_resets_forecast_and_episode():
    r = runtime(); r.step(row(r)); r.step(row(r, 20)); r.step(row(r, 40))
    result = r.step(row(r, 101))
    assert result['A']['status'] == 'available' and not result['A']['decision']['notification']
    assert result['B']['unavailable_reason'] == 'insufficient_valid_history'


def test_configuration_change_resets_alert_but_retains_original_forecast_history():
    r = runtime(); r.step(row(r)); r.step(row(r, 20))
    changed = row(r, 40); changed['setting_highTemp'] = 2
    result = r.step(changed)
    assert not result['A']['decision']['notification'] and result['B']['status'] == 'available'
    assert len(r._adapter.episodes.states[r._key]['hist']) == 1


def test_invalid_input_cannot_reset_notification_cooldown():
    r = runtime(); r.step(row(r)); assert r.step(row(r, 20))['A']['decision']['notification']
    bad = row(r, 40); bad['vce_on_median'] = None
    r.step(bad)
    for t in (60, 80, 100, 120):
        assert not r.step(row(r, t))['A']['decision']['notification']
    assert r.step(row(r, 140))['A']['decision']['notification']


def test_two_normal_captures_close_episode_and_allow_later_notification():
    r = runtime(); r.step(row(r)); r.step(row(r, 20))
    r.step(row(r, 40, 1)); r.step(row(r, 60, 1))
    assert not r._adapter.episodes.states[r._key]['active']
    for t in (80, 100, 120): assert not r.step(row(r, t))['A']['decision']['notification']
    assert r.step(row(r, 140))['A']['decision']['notification']


class Regressor:
    def __init__(self, value): self.value = value
    def predict(self, frame): return np.array([self.value])


@pytest.mark.parametrize('value', [np.nan, np.inf, -np.inf, [1., 2.]])
def test_forecast_failure_rolls_back_both_tasks_and_allows_retry(value):
    art = artifact(); model = Regressor(value)
    art['selected_B'].update(name='ridge', model=model)
    r = runtime(art=art)
    r.step(row(r)); r.step(row(r, 20)); before = state(r)
    with pytest.raises(InverterInferenceError): r.step(row(r, 40))
    assert state(r) == before
    model.value = 2.
    assert r.step(row(r, 40))['B']['status'] == 'available'


def test_monitoring_failure_cannot_advance_clock():
    art = artifact(); model = Regressor(np.nan); art['selected_A'].update(name='ridge', model=model)
    r = runtime(art=art); before = state(r)
    with pytest.raises(InverterInferenceError): r.step(row(r))
    assert state(r) == before
    model.value = 1.
    assert r.step(row(r))['A']['status'] == 'available'


@pytest.mark.parametrize('q', [True, -1, np.nan, np.inf])
def test_invalid_calibration_rejected(q):
    art = artifact(); art['q_A'] = q
    with pytest.raises(ValueError): runtime(art=art)


def test_wrong_fold_and_feature_order_rejected():
    with pytest.raises(ValueError): runtime(art=artifact('Device3'))
    art = artifact(); art['features_A'] = list(reversed(FEATURES_A))
    with pytest.raises(ValueError): runtime(art=art)


def test_numpy_scalars_accepted_and_input_not_mutated():
    r = runtime(); incoming = row(r); incoming['vce_on_median'] = np.float64(2)
    incoming['switching_capture'] = np.bool_(True); incoming['capture_index'] = np.int64(0)
    before = deepcopy(incoming)
    assert r.step(incoming)['A']['status'] == 'available'
    assert incoming == before


def test_interval_overflow_rolls_back_state():
    art = artifact(); art['selected_A']['constant'] = 1e308; art['q_A'] = 1e308
    r = runtime(art=art); before = state(r)
    with pytest.raises(InverterInferenceError): r.step(row(r))
    assert state(r) == before


def test_import_without_generated_results_is_read_only(tmp_path):
    import shutil
    import subprocess
    scripts = tmp_path / 'scripts'; scripts.mkdir()
    for name in ('train_inverter_models.py', 'prepare_inverter_tasks.py'):
        shutil.copyfile(ROOT / 'components/inverter/scripts' / name, scripts / name)
    result = subprocess.run([sys.executable, '-c', 'import train_inverter_models'],
                            cwd=scripts, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / 'results').exists()
