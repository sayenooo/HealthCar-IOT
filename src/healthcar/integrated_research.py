"""Research-only HealthCar evidence orchestration (Iteration 7).

Three INDEPENDENT assets, three incompatible measurement contexts:
  - Tesla Model 3 trip: observed speed/acceleration/power; no BMS state.
  - Chevrolet Bolt standalone pack: BMS recovery time series; no driving.
  - NASA 18650 lab cells: measured capacity-vs-cycle; no in-car telemetry.

Do not join these observations or compute a fleet/vehicle-wide failure risk.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Sequence
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ReviewEpisode:
    asset_id: str
    start: str
    end: str
    observations: int
    span_s: float
    reason: str


def summarize_episodes(
    times: Sequence,
    flags: Sequence,
    *,
    asset_id: str,
    gap_limit_s: float,
    reason: str,
    time_kind: str = 'numeric',
) -> list[dict]:
    """Collapse strictly adjacent flagged observations into episodes.

    Never connect across an unflagged observation. Timestamps must be unique,
    strictly increasing and gap_limit_s must be positive. Timestamps never
    interpreted as model input: this is reporting-only postprocessing.
    """
    if not asset_id or not reason or gap_limit_s <= 0:
        raise ValueError('Episode metadata/gap threshold invalid')
    if len(times) != len(flags):
        raise ValueError('Flag/time lengths differ')
    if time_kind == 'numeric':
        numeric = pd.to_numeric(pd.Series(times), errors='coerce').to_numpy(dtype=float)
        printable = [str(float(t)) for t in numeric]
    elif time_kind == 'utc':
        ts = pd.to_datetime(list(times), errors='raise', utc=True)
        numeric = np.asarray(ts.astype('int64'), dtype=float) / 1e9
        printable = [t.isoformat() for t in ts]
    else:
        raise ValueError('Time kind must be numeric or utc')
    if not np.isfinite(numeric).all() or (len(numeric) > 1 and np.any(np.diff(numeric) <= 0)):
        raise ValueError('Episode timestamps must be finite, unique and increasing')
    if any(not isinstance(x, (bool, np.bool_)) for x in flags):
        raise ValueError('Flags must be genuine booleans, not truthy strings/numbers')
    episodes = []
    current_start = None
    previous = None
    n = 0

    def close_episode():
        if current_start is not None:
            episodes.append(asdict(ReviewEpisode(
                asset_id=asset_id,
                start=printable[current_start],
                end=printable[previous],
                observations=n,
                span_s=round(float(numeric[previous]-numeric[current_start]), 3),
                reason=reason,
            )))

    for i, flag in enumerate(flags):
        if not flag:
            close_episode()
            current_start = None
            previous = None
            n = 0
            continue
        if current_start is None:
            current_start = i
            n = 1
        elif (previous is not None and i == previous + 1
              and numeric[i] - numeric[previous] <= gap_limit_s + 1e-8):
            n += 1
        else:
            close_episode()
            current_start = i
            n = 1
        previous = i
    close_episode()
    return episodes


def _stable_boolean(series: pd.Series, label: str) -> list[bool]:
    values=series.tolist()
    if any(not isinstance(x,(bool,np.bool_)) for x in values):
        raise ValueError(f'{label} must have boolean dtype')
    return values


def tesla_assessment(scored: pd.DataFrame, model_summary: dict) -> tuple[dict, list[dict]]:
    needed = {'time_s','segment','battery_power_kw','predicted_power_kw','abs_residual_kw',
              'flag_review','flag_ml_novelty','flag_unexpected_power'}
    if missing := needed-set(scored.columns):
        raise ValueError(f'Tesla assessment missing fields {sorted(missing)}')
    d=scored.reset_index(drop=True)
    if list(d.segment.unique())!=['train','validation','test']:
        raise ValueError('Unexpected Tesla segment order')
    if d.loc[d.segment.ne('test'),'flag_review'].astype(bool).any():
        raise ValueError('Non-test Tesla row flagged; possible evaluation leakage')
    held=d[d.segment=='test'].copy()
    for col in ['battery_power_kw','predicted_power_kw','abs_residual_kw']:
        if not np.isfinite(held[col].to_numpy(dtype=float)).all():
            raise ValueError('Tesla test observations have nonfinite evidence')
    flags=_stable_boolean(held.flag_review,'Tesla alert')
    if len(held)!=model_summary['test_windows'] or sum(flags)!=model_summary['test_review_windows']:
        raise ValueError('Tesla test evidence/summary mismatch')
    observed_mae=float(np.abs(held.battery_power_kw-held.predicted_power_kw).mean())
    if not np.isclose(observed_mae,model_summary['best_ml_test_mae_kw'],rtol=1e-6):
        raise ValueError('Tesla published MAE and scored rows disagree')
    episodes=summarize_episodes(held.time_s.tolist(), flags,asset_id='TESLA_MODEL3_PUBLISHED_TRIP',
                                gap_limit_s=2.01,reason='UNUSUAL_POWER_RESIDUAL_OR_NOVEL_OPERATING_POINT')
    item={
        'asset_id':'TESLA_MODEL3_PUBLISHED_TRIP',
        'asset_type':'passenger_ev_trip',
        'evidence_domain':'driving_power',
        'source_data':'REAL source-derived, rounded 2-second windows from Tesla3_full.csv',
        'source_url':model_summary['source_url'],
        'source_digest':model_summary['source_git_blob_sha'],
        'physical_context':'Tesla Model 3 driving; no battery capacity or BMS cell telemetry',
        'assessment_type':'power_expectation_and_novelty_screening',
        'model':model_summary['selected_model'],
        'total_observations':int(len(d)),
        'heldout_observations':int(len(held)),
        'heldout_review_flags':sum(flags),
        'heldout_review_episodes':len(episodes),
        'metric_test_mae_kw':round(observed_mae,6),
        'fault_probability':None,
        'fault_ground_truth_available':False,
        'soh_forecast_available':False,
        'health_status':'UNVERIFIED_OPERATING_PATTERN' if sum(flags) else 'NO_RESEARCH_ALERT',
        'owner_message':('Some driving-power readings differ from this research model expectation. '
                         'Review operating context and recheck if repeated. '
                         'This is not a fault diagnosis or indication the car is unsafe.'),
        'limitations':('Single short driving session; no fault labels, pack temperature, SoC or cell data. '
                       'Residual threshold reused validation data after selection; not independently calibrated.'),
    }
    return item,episodes


def bolt_assessment(scored: pd.DataFrame, model_summary: dict, audit: dict) -> tuple[dict, list[dict]]:
    required={'timestamp_utc','segment','novelty_alert','cell_delta_mv','novelty_score'}
    if missing:=required-set(scored.columns):
        raise ValueError(f'Bolt assessment missing fields {sorted(missing)}')
    d=scored.reset_index(drop=True)
    if list(d.segment.unique())!=['train','heldout']:
        raise ValueError('Unexpected Bolt segment order')
    held=d[d.segment=='heldout']
    flags=_stable_boolean(held.novelty_alert,'Bolt novelty')
    if len(held)!=model_summary['heldout_rows'] or sum(flags)!=model_summary['heldout_flag_count']:
        raise ValueError('Bolt evidence/summary mismatch')
    episodes=summarize_episodes(held.timestamp_utc.tolist(),flags,
                                asset_id='BOLT_STANDALONE_PACK',gap_limit_s=30.01,
                                time_kind='utc',reason='NOVEL_RELATIVE_TO_EARLY_STATIONARY_PACK_BASELINE')
    item={
        'asset_id':'BOLT_STANDALONE_PACK',
        'asset_type':'stationary_ev_battery_pack',
        'evidence_domain':'cell_balance_recovery',
        'source_data':'REAL selected source BMS measurements, standalone pack',
        'source_url':audit['source_url'],
        'source_digest':audit['source_blob_sha'],
        'physical_context':audit['context'],
        'assessment_type':'pack_novelty_screening',
        'model':model_summary['model'],
        'total_observations':int(len(d)),
        'heldout_observations':int(len(held)),
        'heldout_review_flags':sum(flags),
        'heldout_review_episodes':len(episodes),
        'initial_cell_delta_mv':float(d.cell_delta_mv.iloc[0]),
        'final_cell_delta_mv':float(d.cell_delta_mv.iloc[-1]),
        'fault_probability':None,
        'fault_ground_truth_available':False,
        'soh_forecast_available':False,
        'health_status':'UNVERIFIED_PACK_RECOVERY_PATTERN' if sum(flags) else 'NO_RESEARCH_ALERT',
        'owner_message':('Standalone pack recovery measurements are research evidence. '
                         'Do not use these events to assess a particular road-going vehicle.'),
        'limitations':('Pack operated outside the vehicle; selected recovery period, no fault labels. '
                       'The source descriptive 100 mV reference is not a universal safety threshold.'),
    }
    return item,episodes


def laboratory_assessment(forecast:dict) -> dict:
    required={'battery_id','observed_soh_percent','forecast_soh_percent','horizon_cycles',
              'model_name','origin_cycle','research_only'}
    if missing:=required-set(forecast):
        raise ValueError(f'Capacity forecast missing {sorted(missing)}')
    if not forecast['research_only']:
        raise ValueError('SOH forecast must be designated research-only')
    measured=float(forecast['observed_soh_percent']);future=float(forecast['forecast_soh_percent'])
    if not np.isfinite([measured,future]).all() or not (0<measured<=110 and 0<=future<=110):
        raise ValueError('SOH scale out of range: percent expected, not fraction')
    return {
        'asset_id':f"NASA_LAB_{forecast['battery_id']}",
        'asset_type':'laboratory_lithium_ion_cell',
        'evidence_domain':'battery_capacity_aging',
        'source_data':'REAL NASA secondary laboratory discharge capacity extraction',
        'source_url':'https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/',
        'physical_context':'Individual laboratory 18650 cell, not a Tesla or Chevrolet Bolt pack',
        'assessment_type':'rolling_origin_soh_forecast',
        'model':forecast['model_name'],
        'last_observed_cycle':int(forecast['origin_cycle']),
        'forecast_horizon_cycles':int(forecast['horizon_cycles']),
        'measured_soh_pct':round(measured,4),
        'forecast_soh_pct':round(future,4),
        'fault_probability':None,
        'fault_ground_truth_available':False,
        'soh_forecast_available':True,
        'health_status':'LAB_CAPACITY_DECLINE_BELOW_80_PCT_REFERENCE' if measured<80 else 'LAB_CAPACITY_REFERENCE_ABOVE_80_PCT',
        'owner_message':('Research capacity-aging forecast for a laboratory cell only. '
                         'Do not apply the 80% reference as an OEM diagnostic limit for a vehicle.'),
        'limitations':('Short-horizon laboratory cycle prediction; requires known repeated capacity measurements. '
                       'No physical link to either monitored EV dataset and no calibrated failure risk.'),
    }


def integrated_report(assessments: list[dict], tesla_episodes: list[dict], bolt_episodes: list[dict]) -> dict:
    ids=[item['asset_id'] for item in assessments]
    if len(ids)!=len(set(ids)):
        raise ValueError('Repeated asset IDs prohibited')
    kinds={item['asset_type'] for item in assessments}
    if not {'passenger_ev_trip','stationary_ev_battery_pack','laboratory_lithium_ion_cell'}.issubset(kinds):
        raise ValueError('Missing separate evidence domains; cannot pretend complete vehicle health')
    if any(item.get('fault_probability') is not None or item.get('fault_ground_truth_available') is not False
           for item in assessments):
        raise ValueError('Unvalidated fault probabilities/labels may not enter this research report')
    return {
        'project':'HealthCar',
        'iteration':7,
        'system_stage':'research_decision_support_not_vehicle_deployment',
        'cross_asset_fusion_allowed':False,
        'single_vehicle_health_score_available':False,
        'fault_risk_model_validated':False,
        'evaluation_status':'Independent research studies; no common-vehicle synchronized sensor stream',
        'number_of_independent_assets':len(assessments),
        'driving_trip_test_review_episodes':len(tesla_episodes),
        'standalone_pack_heldout_review_episodes':len(bolt_episodes),
        'assessments':assessments,
        'blocked_interpretations':[
            'Do not combine Tesla drive, Bolt stationary battery and NASA cells into one vehicle health score.',
            'Anomaly scores are not calibrated risks of failure.',
            'No controlled evaluation of fault detection precision/recall without real labels.',
            'A capacity forecast for a NASA lab cell cannot be assigned to Tesla Model 3 or Bolt.'
        ],
        'next_validation':'Ingest synchronized SoC/current/voltage/temperature + speed from the SAME production EV, and obtain independent diagnostic labels where possible.',
    }
