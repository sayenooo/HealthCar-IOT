"""Freeze cohort QC and the two planned tasks before fitting models."""
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1];O=ROOT/'results'
def dump(name,x):
    (O/name).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
INPUTS=['setting_supplyVoltage','setting_gateVoltage','setting_switchingFrequency','setting_dutyCycle','setting_highTemp','gate_q05','gate_q95','on_fraction']
def causal_rows(d):
    """Use only three successive observations within one source session."""
    out=[]
    for (dev,session),g in d.groupby(['device_id','session_id'],sort=True):
        records=g.sort_values('epoch').to_dict('records')
        for i in range(2,len(records)):
            a,b,c=records[i-2:i+1]
            if not (0<b['epoch']-a['epoch']<=60 and 0<c['epoch']-b['epoch']<=60):continue
            r={k:c[k] for k in ['device_id','session_id','epoch','capture_index','source_member']+INPUTS}
            r.update(vce_now=c['vce_on_median'],vce_lag1=b['vce_on_median'],vce_lag2=a['vce_on_median'],
                slope_per_s=(c['vce_on_median']-a['vce_on_median'])/(c['epoch']-a['epoch']),
                lag1_epoch=b['epoch'],lag2_epoch=a['epoch'])
            out.append(r)
    return pd.DataFrame(out)
def main():
    d=pd.read_csv(O/'waveform_features.csv')
    # Resolve second-rounded timestamp collisions by quarantining the whole group.
    reasons=pd.Series('',index=d.index)
    reasons[d.session_id.str.contains('check')]='short_check_session_not_aging'
    candidates=d[reasons.eq('')]
    collision=candidates.duplicated(['device_id','session_id','epoch'],keep=False)
    reasons.loc[candidates.index[collision]]='ambiguous_repeated_epoch'
    candidates=d[reasons.eq('')]
    good=candidates[INPUTS+['vce_on_median']].notna().all(axis=1)&candidates.setting_age_s.between(0,60)&candidates.switching_capture
    reasons.loc[candidates.index[~good]]='missing_or_stale_context_or_no_switching'
    excluded=d[reasons.ne('')].copy();excluded['exclusion_reason']=reasons[reasons.ne('')]
    excluded.to_csv(O/'quarantined_captures.csv',index=False)
    cohort=d[reasons.eq('')].sort_values(['device_id','session_id','epoch']).copy()
    cohort.to_csv(O/'modeling_cohort.csv',index=False)
    features=causal_rows(cohort);features.to_csv(O/'B_causal_features.csv',index=False)
    pairs=[]
    for r in features.to_dict('records'):
        g=cohort[(cohort.device_id==r['device_id'])&(cohort.session_id==r['session_id'])]
        eligible=g[g.epoch.between(r['epoch']+48,r['epoch']+72)].copy()
        if eligible.empty:continue
        # Target matching is retrospective; no future values enter feature columns.
        eligible['distance']=(eligible.epoch-r['epoch']-60).abs()
        target=eligible.sort_values(['distance','epoch']).iloc[0]
        pairs.append(dict(device_id=r['device_id'],session_id=r['session_id'],epoch=r['epoch'],
            capture_index=r['capture_index'],target_epoch=float(target.epoch),
            actual_horizon_s=float(target.epoch-r['epoch']),target_vce_on=float(target.vce_on_median)))
    pd.DataFrame(pairs).to_csv(O/'B_future_targets.csv',index=False)
    devices=sorted(cohort.device_id.unique())
    roles=[dict(fold=i+1,test=devices[i],calibration=devices[(i+1)%4],tuning=devices[(i+2)%4],fit=devices[(i+3)%4]) for i in range(4)]
    cards=dict(protocol_version='inverter-start-v1',status='FIXED_BEFORE_MODEL_FIT',
        scope='Four accelerated-aging IGBTs; component evidence only; not complete EV inverter validation.',
        exclusions=['two other archive devices with different protocols','pristine SMU devices not longitudinal aging','all short check sessions','all within-session timestamp collision groups','missing settings or settings older than 60 s'],
        A=dict(task='CURRENT_CONDITIONAL_VCE_DEVIATION',target='Median collector-emitter voltage where recorded gate voltage >5 within a switching capture',
            unit='source-recorded volts; accuracy not independently calibrated',inputs=INPUTS,
            baselines=['training median','standardized Ridge alpha=1'],candidate='RandomForest 200 trees min_samples_leaf=10 random_state=19',
            selection='lowest tuning MAE; ties prefer simpler baseline; refit on fit+tuning only',
            calibration='separate physical device: 90% empirical absolute-residual quantile',
            outputs=['expected current Vce indicator','residual','empirical interval','deviation flag'],
            metrics=['MAE','RMSE','empirical interval coverage and width','flag proportion, not false-alarm rate'],
            no_fault_labels=True,healthy_reference_available=False,
            interpretation='Deviation from conditional source-data reference; no failure diagnosis, sensitivity or specificity claim.'),
        B=dict(task='FUTURE_MEASURED_VCE_INDICATOR',target='Future on-region Vce median at 60s +/-12s, closest observed timestamp; tie earlier',
            nominal_horizon_s=60,tolerance_s=12,inputs=INPUTS+['vce_now','vce_lag1','vce_lag2','slope_per_s'],
            causality='Three chronological observations in same session, each gap <=60s; no interpolation across sessions or future inputs.',
            baselines=['persistence','past 3-observation linear slope extrapolated 60s'],
            candidates=['standardized Ridge alpha=1','RandomForest 200 trees min_samples_leaf=10 random_state=19'],
            selection='lowest tuning MAE; separately preserve best tuning baseline; no test-based retuning',
            calibration='90% empirical absolute-residual quantile from a separate device; temporal dependence prevents coverage guarantee',
            evaluation='same samples for all candidates; include setting changes; report actual horizons; equal device weight',
            improvement_criterion='mean heldout-device MAE at least 5% below best tuning baseline',
            metrics=['MAE','RMSE','per-device error','90% empirical interval coverage and width'],
            failure_probability=False,RUL=False),
        outer_device_roles=roles,small_sample_limit='Only 4 physical devices; one device per fit/tuning/calibration/test role; exploratory estimates, no fleet claims.',
        downstream=['causal replay and abstention checks','HealthCar shared event contract; fault_probability must remain null','complete report including negative findings'])
    dump('inverter_task_cards.json',cards)
    summary=dict(audit_only=True,models_trained=False,cohort_rows=len(cohort),causal_feature_rows=len(features),future_target_pairs=len(pairs),
        exclusions=excluded.exclusion_reason.value_counts().to_dict(),devices=devices,
        cohort_by_device=cohort.groupby('device_id').size().to_dict(),
        task_cards_sha256=hashlib.sha256((O/'inverter_task_cards.json').read_bytes()).hexdigest())
    dump('preparation_summary.json',summary)
    dump('inverter_milestone_status.json',dict(status='IN_PROGRESS_SOURCE_AUDIT_AND_TASK_PROTOCOL_READY',
        C1='COMPLETE_TWO_TASK_CARDS_FIXED',C2='COMPLETE_SELECTED_FOUR_DEVICE_SOURCE_AUDIT_AND_QC',
        C3='PENDING_MONITORING_EXPERIMENT',C4='PENDING_FORECAST_EXPERIMENT',C5='PENDING_REPLAY_AND_SHARED_CONTRACT',C6='STARTING_STAGE_REPORT_ONLY',
        models_trained=False,subplan_closed=False,EV_inverter_validated=False,
        next_action='Fit and compare the frozen monitoring and forecasting candidates on physical-device-heldout splits.'))
    dump('healthcar_component_registry.json',dict(battery='chosen research experiments completed',motor='chosen research experiments completed; negative forecast comparison retained',
        inverter='in progress: source audit and fixed two-task protocol',thermal='planned',charging='planned',
        registry_scope='Status snapshot for the inverter starting stage; not proof of EV-domain validation.'))
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
