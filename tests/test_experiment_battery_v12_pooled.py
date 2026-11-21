"""Leakage, normalization, threshold and provenance guards for pooled development."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import experiment_battery_v12_pooled as m


def groups():
    rng = np.random.default_rng(91)
    out = {}
    for i, s in enumerate(m.SOURCES):
        f = pd.DataFrame(rng.normal(size=(30, 3)), columns=['a', 'b', 'c'])
        f['car'] = np.arange(30) + i*100
        f['label'] = [0]*10 + [1]*4 + [0]*9 + [0]*4 + [1]*3
        out[s] = dict(fit=f.iloc[:14].copy(), calibration=f.iloc[14:23].copy(), evaluation=f.iloc[23:].copy())
    return out


def test_weights_balance_both_source_and_class():
    s = ['a']*6 + ['b']*4
    y = np.array([0, 0, 0, 0, 1, 1, 0, 1, 1, 1])
    w = m.balanced_weights(s, y)
    assert w.mean() == pytest.approx(1)
    for source in ('a', 'b'):
        for label in (0, 1):
            assert w[(np.array(s) == source) & (y == label)].sum() == pytest.approx(2.5)


def test_weights_reject_missing_fault_class():
    with pytest.raises(ValueError, match='both FIT classes'):
        m.balanced_weights(['a']*3, [0, 0, 0])


def test_normalizer_does_not_use_fault_values():
    f = groups()['brand1']['fit']; names = ['a', 'b', 'c']
    before = m.normal_transform(f, names)
    f.loc[f.label == 1, names] = 1e20
    after = m.normal_transform(f, names)
    for x, y in zip(before, after):
        np.testing.assert_array_equal(x, y)


def test_constant_feature_is_finite_and_clipped():
    f = groups()['brand1']['fit']; f['a'] = 0
    fitted = m.normal_transform(f, ['a']); f['a'] = 1e20
    np.testing.assert_array_equal(m.transform(f, ['a'], fitted), np.full((len(f), 1), 20.))


def test_nonfinite_rejected_without_dropping_vehicle():
    f = groups()['brand1']['fit']; t = m.normal_transform(f, ['a'])
    f.loc[0, 'a'] = np.nan
    with pytest.raises(ValueError, match='Nonfinite'):
        m.transform(f, ['a'], t)


@pytest.mark.parametrize('role', ['calibration', 'evaluation'])
def test_overlap_rejected(role):
    g = groups(); g['brand2'][role].iloc[0, g['brand2'][role].columns.get_loc('car')] = g['brand2']['fit'].car.iloc[0]
    with pytest.raises(ValueError, match='leakage'):
        m.validate_groups(g)


def test_fault_calibration_rejected():
    g = groups(); g['brand1']['calibration']['label'] = 1
    with pytest.raises(ValueError, match='normal-only'):
        m.validate_groups(g)


def test_evaluation_values_and_labels_never_enter_fit(monkeypatch):
    g = groups(); names = ['a', 'b', 'c']
    original = m.train; seen = []
    def audited(kind, x, y, weights):
        seen.append((x.copy(), np.asarray(y).copy(), weights.copy()))
        return original('logistic', x, y, weights)
    monkeypatch.setattr(m, 'train', audited)
    before, cal1 = m.evaluate_groups(g, names)
    fits1 = seen.copy(); seen.clear()
    for source in m.SOURCES:
        g[source]['evaluation'].loc[:, names] = 1e12
        g[source]['evaluation']['label'] = 1 - g[source]['evaluation'].label
        g[source]['calibration'].loc[:, names] = -1e12
    m.evaluate_groups(g, names)
    assert len(seen) == len(fits1) == 8
    for a, b in zip(fits1, seen):
        for av, bv in zip(a, b):
            np.testing.assert_array_equal(av, bv)


def test_evaluation_labels_do_not_change_scores(monkeypatch):
    g = groups(); original = m.train
    monkeypatch.setattr(m, 'train', lambda kind, x, y, w: original('logistic', x, y, w))
    before, _ = m.evaluate_groups(g, ['a', 'b', 'c'])
    for s in m.SOURCES:
        g[s]['evaluation']['label'] = 1 - g[s]['evaluation'].label
    after, _ = m.evaluate_groups(g, ['a', 'b', 'c'])
    for a, b in zip(before, after):
        assert a['raw_score'] == b['raw_score']
        assert a['threshold'] == b['threshold']
        assert a['predicted_anomaly'] == b['predicted_anomaly']
        assert a['label'] != b['label']


def test_boundary_abstention_keeps_conservative_denominator():
    d = m.decision(np.nextafter(.25, 1), .25)
    assert d == dict(predicted_anomaly=0, abstained=True, strict_prediction=1)
    assert m.decision(.5, .25)['predicted_anomaly'] == 1


def test_existing_output_preserved(tmp_path):
    with pytest.raises(ValueError, match='existing output'):
        m.run(tmp_path)


def test_changed_frozen_input_rejected(tmp_path, monkeypatch):
    (tmp_path / 'data').write_text('modified')
    monkeypatch.setattr(m, 'REPO', tmp_path)
    with pytest.raises(ValueError, match='Frozen input changed'):
        m.verify_protocol({'sha256': {'data': '0'*64}})


def test_frozen_actual_inputs():
    m.verify_protocol(json.loads(m.PROTOCOL.read_text()))
