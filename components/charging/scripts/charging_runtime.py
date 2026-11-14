"""Source-bound Charging inference; no fitting or filesystem writes on import.

The current path consumes released 100 ms snapshots. Session history requires
explicit outcome availability and a caller-confirmed completeness watermark.
"""
from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime
import hashlib
import json
import math
from numbers import Integral, Real
from pathlib import Path

import numpy as np
import pandas as pd
from healthcar.component_results import adapt_result, unavailable_result
from run_monitoring import StreamFeatures, F

ROOT = Path(__file__).resolve().parents[1]
SOURCES = json.loads((ROOT / 'reference/runtime_sources.json').read_text())
RISK = json.loads((ROOT / 'session_risk_protocol.json').read_text())
NUM, CAT = RISK['numeric_features'], RISK['categorical_features']
FLAGS = ['is_full_charge', 'is_user_stop', 'is_nonsystem_fault', 'is_system_issue', 'is_EV_fault', 'is_other_fault']
MON_DOMAIN = 'controlled_PQ_charging_response_main_subset_no_physical_EV_holdout'
RISK_DOMAIN = 'China_released_completed_sessions_temporal_test_known_charging_posts'


class ChargingInferenceError(RuntimeError):
    """Model inference failed; prediction state was not advanced."""


def finite(value):
    try:
        return isinstance(value, Real) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)
    except OverflowError:
        return False


def stamp(value):
    if not isinstance(value, (str, datetime, pd.Timestamp)):
        raise ValueError('Expected a source-local timestamp')
    if isinstance(value, str):
        datetime.fromisoformat(value)
    value = pd.Timestamp(value)
    if pd.isna(value) or value.tzinfo is not None:
        raise ValueError('Invalid or timezone-qualified source timestamp')
    return value


def protocol_hash(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


class ChargingCurrentRuntime:
    def __init__(self, trial_id, bundle):
        if not isinstance(trial_id, str) or trial_id not in SOURCES['trials']:
            raise ValueError('Unknown controlled recording')
        self.binding = SOURCES['trials'][trial_id]
        if (not isinstance(bundle, Mapping) or type(bundle.get('fold')) is not int
                or bundle['fold'] != self.binding['fold'] or bundle.get('features') != F
                or bundle.get('protocol_sha256') != protocol_hash('monitoring_protocol.json')
                or bundle.get('name') not in ('persistence', 'linear_trend', 'ridge_delta', 'random_forest_delta')
                or any(not finite(bundle.get(k)) or bundle[k] < 0 for k in ('q90_a', 'threshold_a'))):
            raise ValueError('Invalid current model bundle')
        if bundle['name'] not in ('persistence', 'linear_trend') and not callable(getattr(bundle.get('model'), 'predict', None)):
            raise ValueError('Missing regression model')
        self.bundle = dict(bundle, features=list(F))
        self.trial_id = trial_id
        self.asset_id = 'OSF94gkc_trial_' + trial_id
        self.source_id = 'OSF94gkc:' + self.binding['sha256']
        self.features = StreamFeatures()
        self._reset()

    def _reset(self):
        self.features.h = []
        self.pending = None
        self.episode = dict(outside=0, inside=0, active=False, last=None)

    def _unavailable(self, kind, reason, t=None):
        return unavailable_result(task='charging_current_response_' + kind,
            asset_id=self.asset_id, source_id=self.source_id, evidence_domain=MON_DOMAIN,
            horizon=.1 if kind == 'expectation' else 0, reason=reason, as_of=t)

    def _both(self, reason, t=None):
        return dict(input_quality=reason, **{k:self._unavailable(k, reason, t) for k in ('monitoring', 'expectation')})

    def _event(self, kind, issued, target, estimate, observed=None, review=False, notice=False):
        monitoring = kind == 'monitoring'
        q = float(self.bundle['q90_a'])
        raw = dict(asset_id=self.asset_id, source_id=self.source_id, asset_type='controlled_charging_test_recording',
            component='charging', task='charging_current_response_' + kind,
            time_basis='seconds_since_individual_recording_start', as_of=target if monitoring else issued,
            target='signed_battery_current', horizon=0 if monitoring else .1, horizon_unit='seconds',
            observed=observed, estimate=estimate, unit='A',
            interval=dict(lower=estimate-q, upper=estimate+q, nominal=.9, interpretation=
                'empirical residual interval; no guaranteed coverage' if monitoring else
                'empirical residual interval; numerical equality tolerance 1e-12 A; no coverage guarantee'),
            data_quality='valid_released_file_snapshot', model=self.bundle['name'], model_version='charging-monitor-v1',
            review=review, notification=notice, evidence_domain=MON_DOMAIN, fault_probability=None,
            recommendation=('Устойчивое отклонение тока зарядки: проверить качество измерений, условия питания и ограничения зарядки. Причина неисправности не установлена.' if notice else
                'Наблюдается отклонение тока; продолжить наблюдение.' if review else
                'Нового уведомления нет; исправность оборудования этим не подтверждена.') if monitoring else
                'Сохранить ожидаемый ток для последующей оценки отклонения; это не прогноз поломки.')
        raw['forecast_issued_at' if monitoring else 'expected_snapshot_at'] = issued if monitoring else target
        return adapt_result(raw)

    def step(self, row):
        if (not isinstance(row, Mapping) or not isinstance(row.get('trial_id'), str)
                or row['trial_id'] != self.trial_id or not isinstance(row.get('source_id'), str)
                or row['source_id'] != self.source_id):
            return self._both('source_mismatch')
        t = row.get('time_s')
        if (not finite(t) or not self.binding['first_snapshot']-1e-9 <= t <= self.binding['last_snapshot']+1e-9
                or not math.isclose(t*10, round(t*10), rel_tol=0, abs_tol=1e-8)):
            self._reset()
            return self._both('invalid_time')
        t = float(t)
        if self.features.last is not None and t <= self.features.last:
            self._reset()
            return self._both('non_increasing_time', t)
        clean = dict(trial_id=self.trial_id, time_s=t)
        for key in ('current', 'voltage'):
            clean[key] = float(row[key]) if finite(row.get(key)) else np.nan
            age, source = row.get(key+'_age_s'), row.get(key+'_source_s')
            consistent = (finite(age) and finite(source) and source >= self.binding['time_min_s']-1e-9
                          and math.isclose(t-source, age, rel_tol=0, abs_tol=1e-9))
            clean[key+'_age_s'] = float(age) if consistent else np.inf
        current_valid = np.isfinite(clean['current']) and 0 <= clean['current_age_s'] <= .05
        snapshot = deepcopy((self.features.h, self.features.last, self.features.trial, self.pending, self.episode))
        try:
            if self.pending is not None and math.isclose(t, self.pending['target'], rel_tol=0, abs_tol=1e-9) and current_valid:
                ep = self.episode
                if ep['last'] is None or not math.isclose(t-ep['last'], .1, rel_tol=0, abs_tol=1e-9):
                    ep.update(outside=0, inside=0, active=False)
                review = bool(abs(clean['current']-self.pending['estimate']) > self.bundle['threshold_a']+1e-12)
                ep['outside'] = ep['outside']+1 if review else 0
                ep['inside'] = 0 if review else ep['inside']+1
                notice = bool(ep['outside'] >= 3 and not ep['active'])
                if notice:
                    ep['active'] = True
                if ep['active'] and ep['inside'] >= 2:
                    ep.update(active=False, outside=0)
                ep['last'] = t
                monitoring = self._event('monitoring', self.pending['issued'], t,
                                         self.pending['estimate'], clean['current'], review, notice)
            else:
                self.episode = dict(outside=0, inside=0, active=False, last=None)
                reason = 'missing_input' if not np.isfinite(clean['current']) else 'stale_or_future_input' if not current_valid else 'warmup'
                monitoring = self._unavailable('monitoring', reason, t)
            with np.errstate(over='raise', invalid='raise'):
                f, quality = self.features.push(clean)
                self.pending = None
                if f is None:
                    expectation = self._unavailable('expectation', quality, t)
                else:
                    if self.bundle['name'] == 'persistence':
                        estimate = f['current']
                    elif self.bundle['name'] == 'linear_trend':
                        estimate = f['current'] + .1*f['current_slope_05s']
                    else:
                        delta = np.asarray(self.bundle['model'].predict(np.array([[f[k] for k in F]])), dtype=float)
                        if delta.shape != (1,) or not np.isfinite(delta).all():
                            raise ValueError('Invalid regression output')
                        estimate = float(f['current']+delta[0])
                    if not all(finite(v) for v in (estimate, estimate-self.bundle['q90_a'], estimate+self.bundle['q90_a'])):
                        raise ValueError('Nonfinite current estimate')
                    target = round(t+.1, 9)
                    self.pending = dict(issued=t, target=target, estimate=float(estimate))
                    expectation = self._event('expectation', t, target, float(estimate))
            return dict(input_quality=quality, monitoring=monitoring, expectation=expectation)
        except Exception as exc:
            self.features.h, self.features.last, self.features.trial, self.pending, self.episode = snapshot
            raise ChargingInferenceError('Current inference failed; state restored') from exc


def frozen_training_month_encoding(frame):
    """Capture exact calendar phase representation from frozen TRAIN features.

    This never reads test rows, labels, fault outcomes, probabilities, model
    decisions or a reference prediction. Only 'start', 'role', month_sin/cos.
    The parquet source itself is SHA-256 pinned before any runtime replay.
    """
    required = {'start', 'role', 'month_sin', 'month_cos'}
    if not isinstance(frame, pd.DataFrame) or not required.issubset(frame.columns):
        raise ValueError('Missing frozen training calendar columns')
    train = frame.loc[frame['role'].eq('train'),
                      ['start', 'month_sin', 'month_cos']]
    if train.empty or train['start'].isna().any():
        raise ValueError('Missing original training calendar rows')
    if not train['start'].lt(pd.Timestamp(RISK['train_end'])).all():
        raise ValueError('Calendar lookup may use training timestamps only')
    months = train['start'].dt.month
    output = {}
    for month in range(1, 13):
        values = train.loc[months.eq(month), ['month_sin', 'month_cos']]
        if values.empty or values.isna().any().any():
            raise ValueError('Missing training calendar phase for a month')
        # Every row of the *training* month must contain identical binary
        # calendar encodings; never select a convenient one from test data.
        if len(values.drop_duplicates()) != 1:
            raise ValueError('Inconsistent frozen training month encoding')
        sin, cos = (float(value) for value in values.iloc[0])
        angle = 2 * np.pi * (month - 1) / 12
        if (not np.isfinite(sin) or not np.isfinite(cos)
                or abs(sin - float(np.sin(angle))) > 1e-12
                or abs(cos - float(np.cos(angle))) > 1e-12):
            raise ValueError('Frozen calendar encoding incompatible with formula')
        output[month] = (sin, cos)
    return output


class ChargingSessionRiskRuntime:
    def __init__(self, post_id, bundle, *, training_month_encoding=None):
        if not isinstance(post_id, str) or post_id not in SOURCES['session_source']['posts']:
            raise ValueError('Unknown reported charging post')
        if (not isinstance(bundle, Mapping) or bundle.get('protocol_sha256') != protocol_hash('session_risk_protocol.json')
                or bundle.get('features') != NUM+CAT or bundle.get('numeric') != NUM or bundle.get('categorical') != CAT
                or bundle.get('selected') not in RISK['candidates']
                or not finite(bundle.get('threshold')) or not 0 <= bundle['threshold'] <= 1.000001
                or not finite(bundle.get('train_prevalence')) or not 0 <= bundle['train_prevalence'] <= 1):
            raise ValueError('Invalid session model bundle')
        if bundle['selected'] not in ('train_prevalence', 'causal_charger_history30') and not callable(getattr(bundle.get('model'), 'predict_proba', None)):
            raise ValueError('Missing probability model')
        if bundle.get('calibrator') is not None and not callable(getattr(bundle['calibrator'], 'predict_proba', None)):
            raise ValueError('Invalid probability calibrator')
        self.bundle = dict(bundle, features=list(NUM+CAT), numeric=list(NUM), categorical=list(CAT))
        if training_month_encoding is not None:
            if (not isinstance(training_month_encoding, dict)
                    or set(training_month_encoding) != set(range(1, 13))
                    or any(not isinstance(v, tuple) or len(v) != 2
                           or any(type(x) is not float or not math.isfinite(x)
                                  for x in v)
                           for v in training_month_encoding.values())):
                raise ValueError('Invalid frozen training month encoding')
        self._training_month_encoding = training_month_encoding
        self.post_id = post_id
        self.asset_id = 'CN_figshare28182251_post_' + post_id
        self._completed, self._arrays, self._watermark, self._last_start, self._issued = {}, None, None, None, set()
        self._history_fast = None

    def _identity(self, row):
        if (not isinstance(row, Mapping) or not isinstance(row.get(CAT[0]), str) or row[CAT[0]] != self.post_id
                or not isinstance(row.get('row_id'), Integral) or isinstance(row['row_id'], (bool, np.bool_))
                or not 0 <= row['row_id'] < SOURCES['session_source']['row_count']):
            raise ValueError('Wrong post or row identity')
        source = 'Figshare28182251v3:row_' + str(int(row['row_id']))
        if not isinstance(row.get('source_id'), str) or row['source_id'] != source:
            raise ValueError('Wrong source identity')
        return int(row['row_id']), source

    def confirm_history_through(self, value):
        """Caller asserts all reports strictly earlier than this time were ingested."""
        value = stamp(value)
        if self._watermark is not None and value < self._watermark:
            raise ValueError('History completeness cannot move backwards')
        self._watermark = value

    def record_completion(self, row):
        row_id, _ = self._identity(row)
        if row_id in self._completed:
            raise ValueError('Duplicate completion')
        start, end, available = (stamp(row[k]) for k in ('start', 'end', 'reported_at'))
        if (end <= start or available < end or start < stamp(SOURCES['session_source']['start'])
                or end > stamp(SOURCES['session_source']['end'])):
            raise ValueError('Invalid completion timestamps')
        values = [row.get(k) for k in FLAGS]
        if any(not isinstance(v, (Integral, bool, np.bool_)) or v not in (0, 1) for v in values) or sum(values) != 1:
            raise ValueError('Expected one outcome code')
        if self._watermark is not None and available < self._watermark:
            raise ValueError('Completion contradicts declared history completeness')
        technical = int(any(values[2:5]))
        target = int(technical and (end-start).total_seconds() <= 1800)
        self._completed[row_id] = (end.value, available.value, technical, target)
        self._arrays = None
        self._history_fast = None

    def _features_at(self, t, row):
        if self._arrays is None:
            self._arrays = np.asarray(sorted((end, i, available, tech, target)
                for i, (end, available, tech, target) in self._completed.items()), dtype=np.int64).reshape(-1, 5)
            # In the pinned retrospective dataset, reports are assumed available
            # at their recorded end. In that specific case the two-clock causal
            # constraint collapses to a strict sorted end-time comparison.
            # Use binary search and integer prefix sums for O(log N) history
            # queries; different report latencies keep the original generic
            # two-clock filter unchanged.
            a = self._arrays
            self._history_fast = None
            if len(a) and np.array_equal(a[:, 0], a[:, 2]):
                self._history_fast = (
                    a[:, 0],
                    np.concatenate(([0], np.cumsum(a[:, 3], dtype=np.int64))),
                    np.concatenate(([0], np.cumsum(a[:, 4], dtype=np.int64))),
                )
        a = self._arrays
        f = {k:row[k] for k in CAT}
        if self._history_fast is not None:
            ends, technical_prefix, target_prefix = self._history_fast
            upper = int(np.searchsorted(ends, t.value, side='left'))
            for w in (7, 30):
                lower = int(np.searchsorted(
                    ends, t.value-w*86400*10**9, side='left'))
                n = upper - lower
                tech = int(technical_prefix[upper] - technical_prefix[lower])
                target = int(target_prefix[upper] - target_prefix[lower])
                f['log_completed_'+str(w)+'d'] = float(np.log1p(n))
                f['technical_rate_'+str(w)+'d'] = float((tech+1)/(n+10))
                f['target30_rate_'+str(w)+'d'] = float((target+1)/(n+10))
            prior = a[upper-1] if upper else None
        else:
            known = a[(a[:, 0] < t.value) & (a[:, 2] < t.value)]
            for w in (7, 30):
                history = known[known[:, 0] >= t.value-w*86400*10**9]
                n = len(history)
                f['log_completed_'+str(w)+'d'] = float(np.log1p(n))
                f['technical_rate_'+str(w)+'d'] = float((history[:, 3].sum()+1)/(n+10))
                f['target30_rate_'+str(w)+'d'] = float((history[:, 4].sum()+1)/(n+10))
            prior = known[-1] if len(known) else None
        f['has_history'] = int(prior is not None)
        f['previous_session_technical'] = int(prior[3]) if prior is not None else 0
        f['hours_since_previous_end'] = min((t.value-int(prior[0]))/3.6e12, 720.) if prior is not None else 720.
        f['history_max_end_ns'] = int(prior[0]) if prior is not None else -1
        for name, value, period in [('hour', t.hour+t.minute/60+t.second/3600, 24), ('weekday', t.dayofweek, 7), ('month', t.month-1, 12)]:
            if name == 'month' and self._training_month_encoding is not None:
                f['month_sin'], f['month_cos'] = self._training_month_encoding[t.month]
            else:
                f[name+'_sin'] = float(np.sin(2*np.pi*value/period))
                f[name+'_cos'] = float(np.cos(2*np.pi*value/period))
        return f

    @staticmethod
    def _positive_probability(model, frame):
        p = np.asarray(model.predict_proba(frame), dtype=float)
        if (p.shape != (len(frame), 2) or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any()
                or not np.allclose(p.sum(axis=1), 1, atol=1e-9, rtol=0)
                or not np.array_equal(getattr(model, 'classes_', None), [0, 1])):
            raise ValueError('Invalid probability matrix or class order')
        return p[:, 1]

    def _probabilities(self, frame):
        b = self.bundle
        if b['selected'] == 'train_prevalence':
            p = np.full(len(frame), b['train_prevalence'])
        elif b['selected'] == 'causal_charger_history30':
            p = frame['target30_rate_30d'].to_numpy(float)
        else:
            p = self._positive_probability(b['model'], frame[NUM+CAT])
        if b.get('calibrator') is not None:
            z = np.clip(p, 1e-6, 1-1e-6)
            p = self._positive_probability(b['calibrator'], np.log(z/(1-z)).reshape(-1, 1))
        if p.shape != (len(frame),) or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
            raise ValueError('Invalid probability vector')
        return p

    def _event(self, row_id, t, f, p):
        notify = bool(p >= self.bundle['threshold'])
        return adapt_result(dict(asset_id=self.asset_id, source_id='Figshare28182251v3:row_'+str(row_id),
            asset_type='reported_charging_post_identifier', component='charging', task='session_technical_termination_risk',
            time_basis='source_local_timestamp_timezone_unconfirmed', as_of=t.isoformat(),
            target='reported_technical_fault_coded_session_termination', horizon=30, horizon_unit='minutes',
            observed=None, estimate=float(p), unit='probability', interval=None,
            data_quality='retrospective_asof_history_valid_end_code_latency_assumed', model=self.bundle['selected'],
            model_version='charging-session-risk-v1', review=notify, notification=notify,
            recommendation='Повышен риск зарегистрированного технического завершения сессии в ближайшие 30 минут. Проверьте статус станции и готовность автомобиля к зарядке; причина сбоя не установлена.' if notify else 'Прогноз риска сохранён; низкая оценка не гарантирует успешную зарядку.',
            evidence_domain=RISK_DOMAIN, fault_probability=float(p),
            probability_definition='reported technical session termination within 30 min, not physical component failure',
            history_latest_end=None if f['history_max_end_ns'] == -1 else pd.Timestamp(f['history_max_end_ns']).isoformat()))

    def step_many(self, rows):
        """Atomic prediction batch, ordered by start; completions are ingested separately."""
        outputs, valid = [], []
        last, issued = self._last_start, self._issued.copy()
        for row in rows:
            t, reason = None, None
            source = 'Figshare28182251v3:unresolved_post_' + self.post_id
            try:
                row_id, source = self._identity(row)
            except ValueError:
                reason = 'source_mismatch'
            if reason is None:
                try:
                    t = stamp(row.get('start'))
                    if not stamp(RISK['calibration_end']) <= t < stamp(RISK['test_end']) or t > stamp(SOURCES['session_source']['end']):
                        raise ValueError('Outside frozen inference window')
                except (ValueError, TypeError, OverflowError):
                    reason, t = 'invalid_time', None
            if reason is None and ((last is not None and t < last) or row_id in issued):
                reason = 'non_increasing_time'
            if reason is None and any(not isinstance(row.get(k), str) or not row[k].strip() for k in CAT):
                reason = 'missing_input'
            if reason is None and (self._watermark is None or self._watermark < t):
                reason = 'insufficient_data'
            if reason is not None:
                outputs.append(unavailable_result(task='session_technical_termination_risk', asset_id=self.asset_id,
                    source_id=source, evidence_domain=RISK_DOMAIN, horizon=30, reason=reason,
                    as_of=t.isoformat() if t is not None else None))
            else:
                valid.append((len(outputs), row_id, t, self._features_at(t, row)))
                outputs.append(None)
                last = t
                issued.add(row_id)
        if valid:
            try:
                p = self._probabilities(pd.DataFrame([v[3] for v in valid]))
                for (i, row_id, t, f), prob in zip(valid, p):
                    outputs[i] = self._event(row_id, t, f, float(prob))
            except Exception as exc:
                raise ChargingInferenceError('Session inference failed; prediction state unchanged') from exc
        self._last_start, self._issued = last, issued
        return outputs

    def step(self, row):
        return self.step_many([row])[0]
