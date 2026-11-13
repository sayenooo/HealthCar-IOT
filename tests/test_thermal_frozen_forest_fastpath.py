"""Frozen Thermal single-row forest optimization: numerical parity and safety."""
from pathlib import Path
import sys

import numpy as np
import pytest
from sklearn.ensemble import RandomForestRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/thermal/scripts')]
from thermal_runtime import predict_frozen_single_row


def fitted_forest():
    rng = np.random.default_rng(23)
    train = rng.normal(size=(80, 8))
    target = train[:, 0] + train[:, 2] * 0.7 + np.sin(train[:, 7])
    model = RandomForestRegressor(n_estimators=23, random_state=7, n_jobs=1)
    model.fit(train, target)
    return model, rng


def test_frozen_single_row_exact_scikit_predict_values():
    model, rng = fitted_forest()
    for row in rng.normal(size=(43, 8)):
        x = row.reshape(1, -1)
        assert np.array_equal(predict_frozen_single_row(model, x), model.predict(x))


def test_frozen_forest_unchanged_after_repeated_prediction():
    model, rng = fitted_forest()
    x = rng.normal(size=(1, 8))
    before = model.predict(x)
    for _ in range(10):
        assert np.array_equal(predict_frozen_single_row(model, x), before)
    assert np.array_equal(model.predict(x), before)


def test_invalid_frozen_forest_features_refused():
    model, rng = fitted_forest()
    for bad in [np.ones((1, 7)), np.ones((2, 8)),
                np.full((1, 8), np.nan), np.full((1, 8), np.inf),
                np.full((1, 8), 1e300)]:
        with pytest.raises(ValueError):
            predict_frozen_single_row(model, bad)


def test_other_models_keep_original_predict_dispatch():
    class Stub:
        def __init__(self):
            self.calls = 0
        def predict(self, x):
            self.calls += 1
            return np.array([123.0])
    model = Stub()
    result = predict_frozen_single_row(model, np.ones((1, 8)))
    assert result.tolist() == [123.0] and model.calls == 1


def test_multithread_forest_keeps_original_dispatch():
    model, rng = fitted_forest()
    model.set_params(n_jobs=2)
    x = rng.normal(size=(1, 8))
    assert np.allclose(predict_frozen_single_row(model, x),
                       model.predict(x), atol=1e-15, rtol=0)
