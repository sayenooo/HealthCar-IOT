"""Motor boundary regressions: causal input, isolation, abstention and rollback."""
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/motor/scripts')]
from motor_runtime import (A_FEATURES, BASE_B, FEATURES_B, CARDS, MotorInferenceError,
                           PaderbornConditionRuntime, PronostiaForecastRuntime)


def a_runtime(bearing=None, artifact=None):
    bearing = bearing or CARDS[0]['split'][0]['test'][0]
    artifact = artifact or dict(branch='fusion', threshold=.5, roles=deepcopy(CARDS[0]['split'][0]),
        bundle=dict(name='majority', model=None, features=list(A_FEATURES), constant=1))
    return PaderbornConditionRuntime(bearing_id=bearing, artifact=artifact)


def a_row(runtime, t=0, condition='N15_M07_F10'):
    return dict({k: 1. for k in A_FEATURES}, asset_id=runtime.asset_id, bearing_id=runtime.bearing_id,
        condition_id=condition, source_member=f'{runtime.bearing_id}/{condition}_{runtime.bearing_id}_{t+1}.mat',
        source_datetime=(datetime(2015, 9, 17) + timedelta(seconds=t)).strftime('%d.%m.%Y %H:%M:%S'))


def b_runtime(fold=0, **overrides):
    artifact = dict(roles=deepcopy(CARDS[1]['split'][fold]), selected_model='persistence', model=None,
                    features=list(FEATURES_B), radius_log=.1)
    artifact.update(overrides)
    return PronostiaForecastRuntime(bearing_id=CARDS[1]['split'][fold]['test'][0], artifact=artifact)


def b_row(runtime, t=0):
    return dict({k: 1. for k in BASE_B}, rpm=1800., force_n=4000., elapsed_s=float(t),
        source_file=f'acc_{int(t/10)+1:05d}.csv', bearing_id=runtime.bearing_id, asset_id=runtime.asset_id)


def warm(runtime):
    return [runtime.step(b_row(runtime, t)) for t in range(0, 60, 10)]


def test_a_alert_policy_two_of_three_cooldown_and_regime_isolation():
    r = a_runtime()
    assert not r.step(a_row(r))['decision']['notification']
    assert r.step(a_row(r, 10))['decision']['notification']
    assert not r.step(a_row(r, 20))['decision']['notification']
    assert not r.step(a_row(r, 20, 'N09_M07_F10'))['decision']['notification']
    assert r.step(a_row(r, 30, 'N09_M07_F10'))['decision']['notification']
    for t in (30, 40, 50, 60):
        assert not r.step(a_row(r, t))['decision']['notification']
    assert r.step(a_row(r, 70))['decision']['notification']


def test_a_gap_clears_episode():
    r = a_runtime(); r.step(a_row(r))
    assert not r.step(a_row(r, 40))['decision']['notification']
    assert r.step(a_row(r, 50))['decision']['notification']


def test_a_invalid_input_preserves_cooldown_and_clock():
    r = a_runtime(); r.step(a_row(r)); r.step(a_row(r, 10))
    row = a_row(r, 20); del row[A_FEATURES[0]]
    assert r.step(row)['status'] == 'unavailable'
    assert r.step(a_row(r, 10))['unavailable_reason'] == 'non_increasing_time'
    assert not r.step(a_row(r, 30))['decision']['notification']
    assert not r.step(a_row(r, 40))['decision']['notification']


@pytest.mark.parametrize('value', [True, np.bool_(True), '1', None, np.nan, np.inf, [1.]])
@pytest.mark.parametrize('kind', ['a', 'b'])
def test_bad_numeric_inputs_abstain(kind, value):
    r = a_runtime() if kind == 'a' else b_runtime()
    row = a_row(r) if kind == 'a' else b_row(r)
    row[A_FEATURES[0] if kind == 'a' else BASE_B[0]] = value
    result = r.step(row)
    assert result['status'] == 'unavailable' and result['prediction']['value'] is None
    assert result['physical_failure_probability'] is None and not result['decision']['notification']


@pytest.mark.parametrize('key', BASE_B + ['rpm', 'force_n'])
def test_b_each_missing_channel_clears_history(key):
    r = b_runtime(); warm(r)
    row = b_row(r, 60); del row[key]
    assert r.step(row)['unavailable_reason'] == 'missing_or_invalid_input'
    assert r.step(b_row(r, 70))['status'] == 'unavailable'


@pytest.mark.parametrize('kind', ['a', 'b'])
def test_wrong_source_has_no_state_effect(kind):
    r = a_runtime() if kind == 'a' else b_runtime()
    row = a_row(r) if kind == 'a' else b_row(r)
    before = deepcopy((r._history, r._last_time))
    for field in ('asset_id', 'bearing_id'):
        bad = dict(row); bad[field] = 'other'
        assert r.step(bad)['unavailable_reason'] == 'source_mismatch'
    bad = dict(row); bad['source_member' if kind == 'a' else 'source_file'] = '../wrong'
    assert r.step(bad)['unavailable_reason'] == 'source_mismatch'
    assert before == (r._history, r._last_time)


def test_b_actual_current_indicator_and_horizon():
    r = b_runtime(); results = warm(r)
    assert all(v['status'] == 'unavailable' for v in results[:5])
    result = results[-1]
    assert result['prediction']['value'] == pytest.approx(1)
    assert result['prediction']['horizon'] == 300
    assert result['prediction']['interval']['lower'] < 1 < result['prediction']['interval']['upper']
    assert result['observation']['value'] is None
    assert not result['decision']['notification']


def test_b_future_and_supplied_history_fields_ignored_input_unchanged():
    a, b = b_runtime(), b_runtime()
    for t in range(0, 80, 10):
        row = b_row(a, t); augmented = dict(row, target_log_rms=999, horizontal_log_rms_lag1=999, now_log_rms=999)
        original = deepcopy(augmented)
        assert a.step(row) == b.step(augmented)
        assert augmented == original
    assert len(a._history) == 6


def test_b_interleaved_bearings_do_not_share_history():
    a, b = b_runtime(), b_runtime(1)
    for t in range(0, 60, 10):
        result = a.step(b_row(a, t))
        if t == 20:
            assert b.step(b_row(b))['status'] == 'unavailable'
    assert result['status'] == 'available'
    assert b.step(b_row(b, 10))['status'] == 'unavailable'
    assert len(b._history) == 2


@pytest.mark.parametrize('time', [None, True, '60', -1, float('nan'), float('inf'), 40, 50])
def test_b_bad_time_preserves_highwater(time):
    r = b_runtime(); warm(r)
    row = b_row(r, 60); row['elapsed_s'] = time
    assert r.step(row)['status'] == 'unavailable'
    assert r._last_time == 50 and r._history == []
    assert r.step(b_row(r, 50))['unavailable_reason'] == 'non_increasing_time'


def test_b_gap_requires_six_fresh_records():
    r = b_runtime(); warm(r)
    results = [r.step(b_row(r, t)) for t in range(80, 140, 10)]
    assert all(v['status'] == 'unavailable' for v in results[:5])
    assert results[-1]['status'] == 'available'


class Regressor:
    def __init__(self, value): self.value = value
    def predict(self, frame): return np.array([self.value])


@pytest.mark.parametrize('value', [np.nan, np.inf, -np.inf, 1e6])
def test_b_model_fault_rolls_back_state(value):
    r = b_runtime(selected_model='ridge', model=Regressor(value))
    for t in range(0, 50, 10): r.step(b_row(r, t))
    before = deepcopy((r._history, r._last_time))
    with pytest.raises(MotorInferenceError): r.step(b_row(r, 50))
    assert before == (r._history, r._last_time)
    r.model = Regressor(.5)
    assert r.step(b_row(r, 50))['status'] == 'available'


class Classifier:
    def predict_proba(self, frame): return np.array([[0, np.nan]])


def test_a_model_fault_has_no_state_effect():
    r = a_runtime(); r.artifact['bundle'].update(name='logistic', model=Classifier())
    with pytest.raises(MotorInferenceError): r.step(a_row(r))
    assert r._history == {} and r._last_time == {} and r._last_notice == {}


@pytest.mark.parametrize('radius', [-1, True, np.nan, np.inf])
def test_invalid_calibration_rejected(radius):
    with pytest.raises(ValueError): b_runtime(radius_log=radius)


def test_artifact_cannot_be_used_on_training_bearing():
    with pytest.raises(ValueError): a_runtime(bearing=CARDS[0]['split'][0]['fit'][0])


def test_a_invalid_clock_resets_episode_without_losing_cooldown():
    r = a_runtime(); r.step(a_row(r)); r.step(a_row(r, 10))
    row = a_row(r, 20); row['source_datetime'] = '2015-09-17T00:00:20+09:00'
    assert r.step(row)['unavailable_reason'] == 'invalid_time'
    assert r._last_time['N15_M07_F10'] == datetime(2015, 9, 17, 0, 0, 10)
    assert not r.step(a_row(r, 20))['decision']['notification']
    assert not r.step(a_row(r, 30))['decision']['notification']


def test_a_distinct_records_with_tied_clock_keep_original_reset_policy():
    r = a_runtime(); row = a_row(r)
    assert not r.step(row)['decision']['notification']
    tied = dict(row, source_member=f'{r.bearing_id}/N15_M07_F10_{r.bearing_id}_2.mat')
    result = r.step(tied)
    assert result['status'] == 'available' and not result['decision']['notification']
    assert r.step(tied)['unavailable_reason'] == 'non_increasing_time'
    assert len(r._seen_sources) == 2


def test_a_numpy_scalars_accepted_without_mutating_input():
    r = a_runtime(); row = a_row(r)
    row[A_FEATURES[0]] = np.float64(1)
    original = deepcopy(row)
    assert r.step(row)['status'] == 'available'
    assert row == original


@pytest.mark.parametrize('kind', ['a', 'b'])
def test_array_identity_is_rejected_without_touching_state(kind):
    r = a_runtime() if kind == 'a' else b_runtime()
    row = a_row(r) if kind == 'a' else b_row(r)
    before = deepcopy((r._history, r._last_time))
    row['asset_id'] = np.array(['wrong', 'wrong'])
    assert r.step(row)['unavailable_reason'] == 'source_mismatch'
    assert before == (r._history, r._last_time)


def test_a_two_of_three_does_not_require_consecutive_flags():
    r = a_runtime()
    assert not r.step(a_row(r))['decision']['notification']
    r.artifact['bundle']['constant'] = 0
    assert not r.step(a_row(r, 10))['decision']['review']
    r.artifact['bundle']['constant'] = 1
    assert r.step(a_row(r, 20))['decision']['notification']
