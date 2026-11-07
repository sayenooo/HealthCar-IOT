"""Bound BMW completed-window inference returning the HealthCar result contract.

One instance owns one original trip and its frozen model/calibration. This is a
research voltage monitor, not NC2023 validation, live OBD ingestion or SOH/RUL.
"""
from collections.abc import Mapping
import math
from numbers import Real

from run_battery import StreamMonitor, ALL, BMW
from healthcar.component_results import adapt_result, unavailable_result


ASSET_ID = 'BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID'
EVIDENCE_DOMAIN = 'retrospective_8_trip_voltage_pattern_screening'
MODEL_VERSION = 'battery_execution_v1'
STATE_FIELDS = ('previous', 'last_time', 'streak', 'last_notice')


def finite_number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


class BatteryInferenceError(RuntimeError):
    """Model execution/output failed; no result or new stream state was accepted."""


class BMWVoltageRuntime:
    """Consume completed 10-second means for a single pinned BMW source trip.

Required fields: asset_id, trip_id, window_end_s and the seven channels in ALL.
Units and aggregation are defined in docs/BATTERY_RUNTIME.md. Every instance
has its own history, alert streak and cooldown. There is no cross-trip state.
"""
    def __init__(self, *, trip_id, bundle, thresholds):
        if not isinstance(trip_id, str) or trip_id not in BMW:
            raise ValueError('Unknown BMW research trip; a new source needs a separate validated adapter')
        if not isinstance(bundle, Mapping) or bundle.get('name') not in {
            'median', 'persistence', 'electrical_ridge', 'context_ridge', 'random_forest'
        }:
            raise ValueError('Unsupported frozen voltage model')
        if bundle['name'] == 'median' and not finite_number(bundle.get('median')):
            raise ValueError('Median model requires a finite frozen value')
        if bundle['name'] not in {'median', 'persistence'} and not callable(getattr(bundle.get('model'), 'predict', None)):
            raise ValueError('Frozen model must expose predict')
        if not isinstance(thresholds, Mapping) or 'global' not in thresholds:
            raise ValueError('Global calibrated threshold is required')
        if any(not finite_number(value) or value < 0 for value in thresholds.values()):
            raise ValueError('Calibrated thresholds must be finite nonnegative numbers')
        self.trip_id = trip_id
        self.source_id = 'BMW_PRIMARY_' + trip_id
        self._monitor = StreamMonitor(dict(bundle), {key: float(value) for key, value in thresholds.items()})

    def _unavailable(self, reason, time=None, *, reset=True, advance=False):
        if reset:
            self._monitor.previous = None
            self._monitor.streak = 0
        if advance:
            self._monitor.last_time = time
        return unavailable_result(task='voltage_monitoring', asset_id=ASSET_ID,
            source_id=self.source_id, evidence_domain=EVIDENCE_DOMAIN, horizon=0,
            reason=reason, as_of=time)

    def step(self, row):
        """Return a normalized research result, or explicitly abstain on bad input.

Wrong/missing source identifiers do not touch this trip's state. Invalid rows
from this trip clear prediction history but preserve cooldown and clock order.
Unexpected model failures raise BatteryInferenceError and roll back state.
"""
        if not isinstance(row, Mapping) or row.get('asset_id') != ASSET_ID or row.get('trip_id') != self.trip_id:
            return self._unavailable('source_mismatch', reset=False)
        time = row.get('window_end_s')
        if not finite_number(time) or time < 10 or not math.isclose(time / 10, round(time / 10), rel_tol=0, abs_tol=1e-7):
            return self._unavailable('invalid_time')
        time = float(time)
        if self._monitor.last_time is not None and time <= self._monitor.last_time:
            return self._unavailable('non_increasing_time', time)
        if any(not finite_number(row.get(key)) for key in ALL):
            return self._unavailable('missing_or_invalid_input', time, advance=True)
        values = {key: float(row[key]) for key in ALL}
        if not (0 <= values['soc_pct'] <= 100 and values['voltage_v'] > 0 and values['speed_kmh'] >= -.5):
            return self._unavailable('invalid_data', time, advance=True)
        snapshot = {key: getattr(self._monitor, key) for key in STATE_FIELDS}
        try:
            answer = self._monitor.step(dict(values, window_end_s=time))
            scored = answer['status'] == 'scored'
            estimate = answer.get('expected_voltage_v')
            threshold = answer.get('threshold_v')
            event = dict(asset_id=ASSET_ID, source_id=self.source_id, asset_type='road_ev',
                component='battery', task='voltage_monitoring', time_basis='trip_elapsed_seconds', as_of=time,
                target='mean_pack_voltage_completed_10s', horizon=0, horizon_unit='seconds',
                observed=values['voltage_v'], estimate=estimate, unit='V',
                interval=None if not scored else dict(lower=estimate-threshold, upper=estimate+threshold,
                    interpretation='empirical residual band, no coverage guarantee'),
                data_quality='valid' if scored else answer['status'], model=self._monitor.bundle['name'],
                model_version=MODEL_VERSION, review=answer['review'], notification=answer['notification'],
                recommendation=answer['recommendation'] if scored else 'Wait for sufficient valid measurements.',
                evidence_domain=EVIDENCE_DOMAIN, fault_probability=None)
            return adapt_result(event)
        except Exception as exc:
            for key, value in snapshot.items():
                setattr(self._monitor, key, value)
            raise BatteryInferenceError('Battery inference failed; stream state was not advanced') from exc
