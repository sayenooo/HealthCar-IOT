"""Frozen laboratory IGBT inference with a session-bound HealthCar result API.

Consumes pre-audited capture features. No waveform extraction, fitting, clock
conversion or EV diagnosis is performed. Both task results commit atomically.
"""
from collections.abc import Mapping
from copy import deepcopy
import json
import math
from numbers import Real
from pathlib import Path

import numpy as np

from train_inverter_models import InverterAdapter, event
from healthcar.component_results import adapt_result, unavailable_result

SOURCES = json.loads((Path(__file__).resolve().parents[1] / 'reference/runtime_sources.json').read_text())
FEATURES_A = SOURCES['features_A']
FEATURES_B = SOURCES['features_B']
DOMAIN = 'NASA accelerated thermally overstressed IGBT; not EV inverter validation'
TASKS = {'A': ('conditional_vce_monitoring', 0), 'B': ('future_vce_indicator', 60)}


def finite_number(value):
    return isinstance(value, Real) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)


class InverterInferenceError(RuntimeError):
    """Neither task result nor new stream state was accepted after a model fault."""


class _CheckedRegressor:
    def __init__(self, model):
        self.model = model

    def predict(self, frame):
        values = np.asarray(self.model.predict(frame), dtype=float)
        if values.shape != (len(frame),) or not np.isfinite(values).all():
            raise ValueError('Invalid raw regression output')
        return values


class IGBTSessionRuntime:
    """One pinned physical IGBT/session with its matching held-out fold model."""
    def __init__(self, *, device_id, session_id, artifact):
        if not isinstance(device_id, str) or not isinstance(session_id, str):
            raise ValueError('Original device and session identifiers are required')
        source = next((s for s in SOURCES['sessions'] if s['device_id'] == device_id and s['session_id'] == session_id), None)
        if source is None:
            raise ValueError('Unknown research session; a new source needs separate validation')
        if not isinstance(artifact, Mapping):
            raise ValueError('A frozen artifact is required')
        roles = next(r for r in SOURCES['roles'] if r['test'] == device_id)
        if artifact.get('roles') != roles or type(artifact.get('fold')) is not int or artifact['fold'] != roles['fold']:
            raise ValueError('Model must belong to the original held-out device fold')
        if artifact.get('features_A') != FEATURES_A or artifact.get('features_B') != FEATURES_B:
            raise ValueError('Frozen feature schema mismatch')
        if artifact.get('protocol_sha256') != SOURCES['files_sha256']['results/models/execution_protocol.json']:
            raise ValueError('Frozen execution protocol mismatch')
        if artifact.get('episode_policy') not in {'single', 'two_of_three', 'two_consecutive'}:
            raise ValueError('Unsupported episode policy')
        # Copy only runtime configuration. Fitted estimators remain read-only.
        frozen = dict(fold=artifact['fold'], roles=dict(roles), features_A=list(FEATURES_A),
                      features_B=list(FEATURES_B), episode_policy=artifact['episode_policy'])
        for task, features, names in [('A', FEATURES_A, {'median', 'ridge', 'random_forest'}),
                                      ('B', FEATURES_B, {'persistence', 'trend', 'ridge', 'random_forest'})]:
            q = artifact.get('q_' + task)
            bundle = artifact.get('selected_' + task)
            if not finite_number(q) or q < 0:
                raise ValueError('Finite nonnegative residual calibration is required')
            if (not isinstance(bundle, Mapping) or bundle.get('task') != task
                    or bundle.get('features') != features or bundle.get('name') not in names):
                raise ValueError('Unsupported frozen model or feature schema')
            bundle = dict(bundle, features=list(features))
            if bundle['name'] == 'median' and not finite_number(bundle.get('constant')):
                raise ValueError('Median model needs a finite constant')
            if bundle['name'] in {'ridge', 'random_forest'}:
                if not callable(getattr(bundle.get('model'), 'predict', None)):
                    raise ValueError('Frozen regressor must expose predict')
                bundle['model'] = _CheckedRegressor(bundle['model'])
            frozen['selected_' + task], frozen['q_' + task] = bundle, float(q)
        self.device_id, self.session_id = device_id, session_id
        self.asset_id, self.source_id = 'NASA_IGBT_' + device_id, source['source_member']
        self.start_epoch = float(source['start_epoch'])
        self._key = (device_id, session_id)
        self._adapter, self._seen_captures = InverterAdapter(frozen), set()

    def _unavailable(self, reason, now=None, *, reset=True, advance=False, capture=None):
        if reset:
            self._adapter.hist.pop(self._key, None)
            state = self._adapter.episodes.states.get(self._key)
            if state is not None:
                # Preserve cooldown and episode count through bad measurements.
                state.update(last=None, cfg=None, hist=[], normal=0, active=False, notified=False)
        if advance:
            self._adapter.last[self._key] = now
            if capture is not None:
                self._seen_captures.add(capture)
        elapsed = None if now is None else now - self.start_epoch
        return {key: unavailable_result(task=task, asset_id=self.asset_id, source_id=self.source_id,
                    evidence_domain=DOMAIN, horizon=horizon, reason=reason, as_of=elapsed)
                for key, (task, horizon) in TASKS.items()}

    def step(self, row):
        """Return {'A': monitoring_result, 'B': forecast_result} in the common schema.

Bad input clears relevant history but preserves time high-water and cooldown.
Model faults roll back both branches, allowing a corrected inference retry.
"""
        identity = {'asset_id': self.asset_id, 'device_id': self.device_id,
                    'session_id': self.session_id, 'source_member': self.source_id}
        if not isinstance(row, Mapping) or any(not isinstance(row.get(k), str) or row[k] != value for k, value in identity.items()):
            return self._unavailable('source_mismatch', reset=False)
        now = row.get('epoch')
        if not finite_number(now) or now < self.start_epoch:
            return self._unavailable('invalid_time')
        now = float(now)
        last = self._adapter.last.get(self._key)
        if last is not None and now <= last:
            return self._unavailable('non_increasing_time', now)
        capture = row.get('capture_index')
        if not finite_number(capture) or capture < 0 or not float(capture).is_integer():
            return self._unavailable('missing_or_invalid_input', now, advance=True)
        capture = int(capture)
        if capture in self._seen_captures:
            return self._unavailable('invalid_data', now)
        keys = FEATURES_A + ['setting_epoch', 'vce_on_median']
        if any(not finite_number(row.get(k)) for k in keys):
            return self._unavailable('missing_or_invalid_input', now, advance=True, capture=capture)
        values = {k: float(row[k]) for k in keys}
        if not 0 <= now - values['setting_epoch'] <= 60:
            return self._unavailable('stale_or_future_context', now, advance=True, capture=capture)
        switching = row.get('switching_capture')
        if not isinstance(switching, (bool, np.bool_)):
            return self._unavailable('missing_or_invalid_input', now, advance=True, capture=capture)
        if not switching:
            return self._unavailable('no_supported_waveform_region', now, advance=True, capture=capture)
        clean = dict(values, device_id=self.device_id, session_id=self.session_id, source_member=self.source_id,
                     epoch=now, capture_index=capture, switching_capture=True)
        before = deepcopy((self._adapter.hist, self._adapter.last, self._adapter.episodes.states))
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise'):
                answers = self._adapter.step(clean)
                for task, answer in answers.items():
                    if answer['status'] == 'scored':
                        fields = ['estimate', 'lower', 'upper'] + (['observed', 'residual'] if task == 'A' else [])
                        if any(not finite_number(answer.get(k)) for k in fields):
                            raise ValueError('Nonfinite inference result')
                    elif task != 'B' or answer.get('reason') != 'insufficient_valid_history':
                        raise ValueError('Unexpected legacy adapter abstention')
                results = {task: adapt_result(event(clean, answer, task, self._adapter.a, self.start_epoch))
                           for task, answer in answers.items()}
        except Exception as exc:
            self._adapter.hist, self._adapter.last, self._adapter.episodes.states = before
            raise InverterInferenceError('Inverter inference failed; neither task advanced') from exc
        self._seen_captures.add(capture)
        return results
