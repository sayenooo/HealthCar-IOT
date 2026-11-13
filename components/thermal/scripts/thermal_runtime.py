"""Causal temperature assessment and forecasts for pinned TUM recording segments."""
from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime
import json
import math
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from run_thermal import StreamFeatures, CFG, FEATURES
from healthcar.component_results import adapt_result, unavailable_result

SOURCES = json.loads((Path(__file__).resolve().parents[1] / 'reference/runtime_sources.json').read_text())
SIGNALS = {v[0]: v[1:] for v in CFG['signals'].values()}
HORIZONS = (10, 30, 60, 120)
DOMAIN = 'TUM_CUPRA_Born_4_vehicle_temperature_research'


def finite_number(value):
    return isinstance(value, Real) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)


def timestamp(value):
    if not isinstance(value, (str, datetime, pd.Timestamp)):
        raise ValueError('Expected a source timestamp')
    if isinstance(value, str):
        datetime.fromisoformat(value)
    t = pd.Timestamp(value)
    if pd.isna(t) or t.tzinfo is not None:
        raise ValueError('Missing or timezone-converted source timestamp')
    return t


def predict_frozen_single_row(model, vector):
    """Equivalent fast one-row prediction for frozen, single-thread RF regressors.

    Tree predictors receive the same float32 feature representation used by
    scikit-learn's forest.predict; the trees are accumulated in the same fixed
    order into float64. The state/feature/clock checks remain in the caller.
    Other estimator types always retain their original predict method.
    """
    if type(model) is not RandomForestRegressor or model.n_jobs != 1:
        return model.predict(vector)
    if vector.shape != (1, model.n_features_in_) or not np.isfinite(vector).all():
        raise ValueError('Invalid frozen forest feature matrix')
    with np.errstate(over="ignore", invalid="ignore"):
        features32 = np.asarray(vector, dtype=np.float32)
    if not np.isfinite(features32).all():
        raise ValueError('Feature overflow in frozen forest float32 conversion')
    total = np.zeros(1, dtype=np.float64)
    estimators = model.estimators_
    if not estimators:
        raise ValueError('Missing frozen forest trees')
    for tree in estimators:
        total += tree.predict(features32, check_input=False)
    return total / len(estimators)

class ThermalInferenceError(RuntimeError):
    """No assessment, forecast or stream state was committed after a model fault."""


class ThermalSessionRuntime:
    """One held-out road EV recording segment; four frozen horizon bundles."""
    def __init__(self, *, asset_id, session_id, bundles):
        if (not isinstance(asset_id, str) or asset_id not in CFG['vehicles']
                or not isinstance(session_id, str) or session_id not in SOURCES['sessions']
                or not session_id.startswith(asset_id + '_')):
            raise ValueError('Unknown vehicle/recording segment')
        if not isinstance(bundles, Mapping) or set(bundles) != set(HORIZONS):
            raise ValueError('All four frozen horizon bundles are required')
        self.bundles = {}
        for h in HORIZONS:
            b = bundles[h]
            if (not isinstance(b, Mapping) or b.get('test_asset') != asset_id or type(b.get('horizon_s')) is not int
                    or b['horizon_s'] != h or b.get('features') != FEATURES
                    or b.get('name') not in {'persistence', 'linear_trend_30s', 'ridge_delta', 'random_forest_delta'}
                    or b.get('model_version') != 'thermal-v1' or b.get('source_commit') != CFG['commit']
                    or b.get('domain') != 'TUM_CUPRA_Born_observed_coolant_inverter_inlet'):
                raise ValueError('Frozen model identity or feature schema mismatch')
            if not finite_number(b.get('q90')) or b['q90'] < 0:
                raise ValueError('Invalid empirical interval calibration')
            if h == 10 and (not finite_number(b.get('threshold')) or b['threshold'] < 0):
                raise ValueError('Invalid monitoring threshold')
            if b['name'] in {'ridge_delta', 'random_forest_delta'} and not callable(getattr(b.get('model'), 'predict', None)):
                raise ValueError('Frozen model must expose predict')
            self.bundles[h] = dict(b, features=list(FEATURES))
        self.asset_id, self.session_id = asset_id, session_id
        self.source_id = 'TUM_UDS_' + session_id
        self.source_start, self.start, self.end = map(pd.Timestamp, SOURCES['sessions'][session_id])
        self._features, self._pending = StreamFeatures(), None
        self._episode = dict(streak=0, inside=0, active=False, last=None)

    def _reset(self):
        self._features.history = []
        self._pending = None
        self._episode = dict(streak=0, inside=0, active=False, last=None)

    def _unavailable(self, h, reason, now=None):
        return unavailable_result(task='coolant_inlet_temperature_monitoring' if h == 10 else 'coolant_inlet_temperature_forecast',
            asset_id=self.asset_id, source_id=self.source_id, evidence_domain=DOMAIN,
            horizon=0 if h == 10 else h, reason=reason, as_of=None if now is None else now.isoformat())

    def _all_unavailable(self, reason, now=None):
        return dict(input_quality=reason, monitoring=self._unavailable(10, reason, now),
                    forecasts={h: self._unavailable(h, reason, now) for h in HORIZONS[1:]})

    def _predict(self, h, f):
        b = self.bundles[h]
        if b['name'] == 'persistence':
            estimate = float(f['temp'])
        elif b['name'] == 'linear_trend_30s':
            estimate = float(f['temp'] + h * f['slope'])
        else:
            vector = np.array([[f[k] for k in FEATURES]], dtype=float)
            if not np.isfinite(vector).all():
                raise ValueError('Nonfinite derived features')
            prediction = np.asarray(predict_frozen_single_row(b['model'], vector), dtype=float)
            if prediction.shape != (1,) or not np.isfinite(prediction).all():
                raise ValueError('Invalid regression output')
            estimate = float(f['temp'] + prediction[0])
        if not all(math.isfinite(v) for v in (estimate, estimate-b['q90'], estimate+b['q90'])):
            raise ValueError('Nonfinite prediction or interval')
        return estimate

    def _result(self, h, issued, target, estimate, observed=None, review=False, notice=False):
        b = self.bundles[h]; monitoring = h == 10
        recommendation = ('Устойчивое отклонение тепловой реакции: проверить качество датчика и условия нагрузки. Причина неисправности не установлена.' if notice else
            ('Отклонение температуры требует наблюдения; это не диагноз.' if review else
             ('Сохранить прогноз для наблюдения за температурой; порог перегрева не установлен.' if not monitoring else 'Нового уведомления нет; исправность системы этим не подтверждается.')))
        return adapt_result(dict(asset_id=self.asset_id, source_id=self.source_id, asset_type='road_ev', component='thermal',
            task='coolant_inlet_temperature_monitoring' if monitoring else 'coolant_inlet_temperature_forecast',
            time_basis='source_timestamp_timezone_unspecified', as_of=(target if monitoring else issued).isoformat(),
            target='coolant_temp_inverter_inlet', horizon=0 if monitoring else h, horizon_unit='seconds',
            observed=observed, estimate=estimate, unit='degC',
            interval=dict(lower=estimate-b['q90'], upper=estimate+b['q90'], nominal=.9,
                          interpretation='empirical residual band on separate calibration sessions; no coverage guarantee'),
            data_quality='valid', model=b['name'], model_version='thermal-v1', review=review, notification=notice,
            recommendation=recommendation, evidence_domain=DOMAIN, fault_probability=None,
            forecast_issued_at=issued.isoformat(), expected_snapshot_at=target.isoformat()))

    def step(self, row):
        if (not isinstance(row, Mapping) or not isinstance(row.get('asset_id'), str) or row['asset_id'] != self.asset_id
                or not isinstance(row.get('session_id'), str) or row['session_id'] != self.session_id):
            return self._all_unavailable('source_mismatch')
        try:
            now = timestamp(row.get('time'))
            if not self.start <= now <= self.end or now.value % 10_000_000_000:
                raise ValueError('Clock outside segment/grid')
        except (ValueError, TypeError, OverflowError):
            self._reset()
            return self._all_unavailable('invalid_time')
        if self._features.last is not None and now <= self._features.last:
            self._reset()
            return self._all_unavailable('non_increasing_time', now)
        clean = dict(time=now, session_id=self.session_id)
        for name, (lo, hi, ttl) in SIGNALS.items():
            value = row.get(name)
            clean[name] = float(value) if finite_number(value) and lo <= value <= hi else np.nan
            age = row.get(name + '_age_s')
            try:
                source = timestamp(row.get(name + '_source_time'))
                actual_age = (now-source).total_seconds()
                valid = finite_number(age) and math.isclose(age, actual_age, rel_tol=0, abs_tol=1e-6) and source >= self.source_start
            except (ValueError, TypeError, OverflowError):
                valid = False
            clean[name + '_age_s'] = float(age) if valid else np.inf
        temp_valid = np.isfinite(clean['temp']) and 0 <= clean['temp_age_s'] <= SIGNALS['temp'][2]
        before = deepcopy((self._features.history, self._features.session, self._features.last, self._pending, self._episode))
        try:
            pending = self._pending
            if pending is not None and pending['target'] == now and temp_valid:
                ep = self._episode
                if ep['last'] is None or (now-ep['last']).total_seconds() != 10:
                    ep.update(streak=0, inside=0, active=False)
                review = bool(abs(clean['temp']-pending['estimate']) > self.bundles[10]['threshold'])
                ep['streak'] = ep['streak']+1 if review else 0
                ep['inside'] = 0 if review else ep['inside']+1
                notice = bool(not ep['active'] and ep['streak'] >= 3)
                if notice: ep['active'] = True
                if ep['active'] and ep['inside'] >= 2: ep.update(active=False, streak=0)
                ep['last'] = now
                monitoring = self._result(10, pending['issued'], now, pending['estimate'], clean['temp'], review, notice)
            else:
                self._episode = dict(streak=0, inside=0, active=False, last=None)
                reason = 'insufficient_data' if not np.isfinite(clean['temp']) else ('stale_or_future_input' if not temp_valid else 'warmup')
                monitoring = self._unavailable(10, reason, now)
            f, quality = self._features.push(clean)
            self._pending = None
            forecasts = {}
            if f is None:
                forecasts = {h: self._unavailable(h, quality, now) for h in HORIZONS[1:]}
            else:
                with np.errstate(over='raise', invalid='raise', divide='raise'):
                    estimates = {h: self._predict(h, f) for h in HORIZONS}
                self._pending = dict(issued=now, target=now+pd.Timedelta(seconds=10), estimate=estimates[10])
                forecasts = {h: self._result(h, now, now+pd.Timedelta(seconds=h), estimates[h]) for h in HORIZONS[1:]}
            return dict(input_quality=quality, monitoring=monitoring, forecasts=forecasts)
        except Exception as exc:
            (self._features.history, self._features.session, self._features.last, self._pending, self._episode) = before
            raise ThermalInferenceError('Thermal inference failed; no result or state was committed') from exc
