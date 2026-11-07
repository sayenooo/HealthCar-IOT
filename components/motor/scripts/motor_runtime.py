"""Source-bound laboratory Motor inference with the shared HealthCar result API.

Inputs are completed-record features, not raw waveforms or live EV telemetry.
Models and calibration are supplied frozen; no fitting occurs here.
"""
from collections.abc import Mapping
from datetime import datetime
import math
from numbers import Real
import re

import numpy as np
import pandas as pd

from train_motor_models import CARDS, BASE_B, FEATURES_B, infer_a, prefix_features, score_b
from healthcar.component_results import TASKS, adapt_result, unavailable_result

A_FEATURES = [f'{signal}_{stat}' for signal in ('phase_current_1', 'phase_current_2', 'vibration_1')
              for stat in ('centered_rms', 'kurtosis', 'crest_factor', 'band_0_1000_fraction',
                           'band_1000_5000_fraction', 'band_5000_20000_fraction')]
A_FEATURES += ['nominal_rpm', 'nominal_torque_nm', 'nominal_force_n']
CONDITIONS = {'N09_M07_F10', 'N15_M01_F10', 'N15_M07_F04', 'N15_M07_F10'}


def finite_number(value):
    return isinstance(value, Real) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)


def check_roles(artifact, bearing_id, task_index):
    if not isinstance(artifact, Mapping) or not isinstance(bearing_id, str):
        raise ValueError('A frozen artifact and source bearing are required')
    roles = artifact.get('roles')
    if not any(roles == split for split in CARDS[task_index]['split']) or bearing_id not in roles['test']:
        raise ValueError('Bearing must belong to the original held-out fold')


class MotorInferenceError(RuntimeError):
    """Inference failed; no stream state was committed and no success was emitted."""


class _CheckedRegressor:
    def __init__(self, model):
        self.model = model

    def predict(self, frame):
        values = np.asarray(self.model.predict(frame), dtype=float)
        if values.shape != (len(frame),) or not np.isfinite(values).all():
            raise ValueError('Invalid raw regressor output')
        return values


class _Runtime:
    def unavailable(self, reason, source=None, now=None):
        return unavailable_result(task=self.task, asset_id=self.asset_id,
            source_id=source or self.asset_id, evidence_domain=self.domain,
            horizon=TASKS[self.task].horizons[0], reason=reason, as_of=now)

    def result(self, *, source, now, estimate, interval=None, review=False, notification=False, recommendation):
        spec = TASKS[self.task]
        event = {k: getattr(spec, k) for k in ('component', 'target', 'unit', 'horizon_unit', 'time_basis', 'asset_type')}
        event.update(task=self.task, asset_id=self.asset_id, source_id=source, as_of=now,
            horizon=spec.horizons[0], observed=None, estimate=estimate, interval=interval,
            data_quality=spec.valid_quality, model=self.model_name, model_version='motor_execution_v1',
            review=review, notification=notification, recommendation=recommendation,
            evidence_domain=self.domain, fault_probability=None)
        return adapt_result(event)


class PaderbornConditionRuntime(_Runtime):
    """One bearing/frozen fusion fold; independent alert state per test regime."""
    task = 'bearing_condition_monitoring'
    domain = 'Paderborn laboratory drive-bearing condition'

    def __init__(self, *, bearing_id, artifact):
        check_roles(artifact, bearing_id, 0)
        bundle = artifact.get('bundle', {})
        if not isinstance(bundle, Mapping):
            raise ValueError('A frozen classifier bundle is required')
        if artifact.get('branch') != 'fusion' or bundle.get('features') != A_FEATURES:
            raise ValueError('The common monitoring stream requires the original fusion feature schema')
        name = bundle.get('name')
        if name not in {'majority', 'rms_threshold', 'logistic', 'svm', 'random_forest'}:
            raise ValueError('Unsupported frozen classification model')
        if not finite_number(artifact.get('threshold')):
            raise ValueError('A finite calibrated decision threshold is required')
        if name == 'majority' and (type(bundle.get('constant')) is not int or bundle['constant'] not in (0, 1)):
            raise ValueError('Invalid majority classifier')
        if name == 'rms_threshold' and (bundle.get('feature') not in A_FEATURES or not finite_number(bundle.get('sign')) or bundle['sign'] not in (-1, 1)):
            raise ValueError('Invalid RMS classifier')
        method = 'decision_function' if name == 'svm' else 'predict_proba'
        if name not in {'majority', 'rms_threshold'} and not callable(getattr(bundle.get('model'), method, None)):
            raise ValueError('Frozen classifier lacks its inference method')
        self.bearing_id, self.asset_id, self.model_name = bearing_id, 'PADERBORN_' + bearing_id, name
        self.artifact = dict(artifact, bundle=dict(bundle, features=list(A_FEATURES)))
        self._history, self._last_time, self._last_notice = {}, {}, {}
        self._seen_sources = set()

    def step(self, row):
        if (not isinstance(row, Mapping)
                or not isinstance(row.get('asset_id'), str) or row['asset_id'] != self.asset_id
                or not isinstance(row.get('bearing_id'), str) or row['bearing_id'] != self.bearing_id):
            return self.unavailable('source_mismatch')
        condition, source = row.get('condition_id'), row.get('source_member')
        if not isinstance(condition, str) or condition not in CONDITIONS or not isinstance(source, str) or not re.fullmatch(
                re.escape(f'{self.bearing_id}/{condition}_{self.bearing_id}_') + r'[1-9][0-9]*\.mat', source):
            return self.unavailable('source_mismatch')
        try:
            if not isinstance(row.get('source_datetime'), str):
                raise ValueError('clock must be original source text')
            now = datetime.strptime(row['source_datetime'], '%d.%m.%Y %H:%M:%S')
        except (ValueError, TypeError):
            self._history.pop(condition, None)
            return self.unavailable('invalid_time', source)
        previous = self._last_time.get(condition)
        if source in self._seen_sources or previous is not None and now < previous:
            self._history.pop(condition, None)
            return self.unavailable('non_increasing_time', source, str(now))
        if any(not finite_number(row.get(key)) for key in A_FEATURES):
            self._history.pop(condition, None)
            self._last_time[condition] = now
            self._seen_sources.add(source)
            return self.unavailable('missing_or_invalid_input', source, str(now))
        try:
            inference = infer_a(self.artifact, {k: float(row[k]) for k in A_FEATURES})
            if inference['status'] != 'scored' or not finite_number(inference['score']):
                raise ValueError('Invalid classifier output')
            flag = bool(inference['prediction'])
            history = list(self._history.get(condition, [])) if previous is not None and 0 < (now-previous).total_seconds() <= 30 else []
            history = (history + [flag])[-3:]
            last = self._last_notice.get(condition)
            notice = bool(flag and len(history) >= 2 and sum(history) >= 2 and (last is None or (now-last).total_seconds() >= 60))
            result = self.result(source=source, now=str(now), estimate='damaged_state' if flag else 'healthy_state',
                review=flag, notification=notice,
                recommendation='Review repeated evidence of bearing damage in the tested drive system.' if flag else 'No damaged-state classification for this record; scope remains the laboratory drive system.')
        except Exception as exc:
            raise MotorInferenceError('Motor classification failed; stream state was not advanced') from exc
        self._history[condition], self._last_time[condition] = history, now
        self._seen_sources.add(source)
        if notice:
            self._last_notice[condition] = now
        return result


class PronostiaForecastRuntime(_Runtime):
    """One held-out bearing; causal six-record history and a 300-second forecast."""
    task = 'future_vibration_indicator'
    domain = 'PRONOSTIA laboratory future vibration indicator'

    def __init__(self, *, bearing_id, artifact):
        check_roles(artifact, bearing_id, 1)
        name = artifact.get('selected_model')
        if name not in {'persistence', 'local_trend', 'ridge', 'random_forest'} or artifact.get('features') != FEATURES_B:
            raise ValueError('Unsupported frozen forecast model or feature schema')
        radius = artifact.get('radius_log')
        if not finite_number(radius) or radius < 0:
            raise ValueError('Finite nonnegative interval calibration is required')
        if name not in {'persistence', 'local_trend'} and not callable(getattr(artifact.get('model'), 'predict', None)):
            raise ValueError('Frozen regressor must expose predict')
        self.bearing_id, self.asset_id, self.model_name = bearing_id, 'PRONOSTIA_' + bearing_id, name
        self.model, self.radius = artifact.get('model'), float(radius)
        self._history, self._last_time = [], None

    def step(self, row):
        if (not isinstance(row, Mapping)
                or not isinstance(row.get('asset_id'), str) or row['asset_id'] != self.asset_id
                or not isinstance(row.get('bearing_id'), str) or row['bearing_id'] != self.bearing_id):
            return self.unavailable('source_mismatch')
        source = row.get('source_file')
        if not isinstance(source, str) or not re.fullmatch(r'acc_[0-9]{5}\.csv', source):
            return self.unavailable('source_mismatch')
        now = row.get('elapsed_s')
        if not finite_number(now) or now < 0:
            self._history = []
            return self.unavailable('invalid_time', source)
        now = float(now)
        if self._last_time is not None and now <= self._last_time:
            self._history = []
            return self.unavailable('non_increasing_time', source, now)
        keys = BASE_B + ['rpm', 'force_n']
        reason = 'missing_or_invalid_input' if any(not finite_number(row.get(k)) for k in keys) else None
        if reason is None and any(row[k] <= 0 for k in BASE_B[:2]):
            reason = 'invalid_data'
        if reason:
            self._history, self._last_time = [], now
            return self.unavailable(reason, source, now)
        history = self._history if self._last_time is not None and np.isclose(now-self._last_time, 10, atol=.01) else []
        history = (history + [dict({k: float(row[k]) for k in keys}, elapsed_s=now)])[-6:]
        try:
            features = prefix_features(history)
            if features is None:
                result = self.unavailable('insufficient_valid_history', source, now)
            else:
                frame = pd.DataFrame([{**features, 'now_log_rms': np.log1p(row['horizontal_centered_rms'])}])
                pred = float(score_b(self.model_name, _CheckedRegressor(self.model), frame)[0])
                if not math.isfinite(pred):
                    raise ValueError('Invalid regression output')
                with np.errstate(over='raise', invalid='raise'):
                    estimate = float(np.expm1(pred))
                    interval = dict(lower=float(np.expm1(max(0, pred-self.radius))), upper=float(np.expm1(pred+self.radius)),
                        interpretation='source-calibrated empirical log interval; no guaranteed coverage')
                result = self.result(source=source, now=now, estimate=estimate, interval=interval,
                    recommendation='Forecast of a future laboratory vibration indicator; compare with later measurements. This is not a remaining-life or EV failure prediction.')
        except Exception as exc:
            raise MotorInferenceError('Motor forecast failed; stream state was not advanced') from exc
        self._history, self._last_time = history, now
        return result
