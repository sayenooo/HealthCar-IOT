"""Independent integrity checks for the starting-stage cohort and task protocol."""
from pathlib import Path
import json,hashlib,sys,io,zipfile
import numpy as np
import pandas as pd
import scipy.io
from prepare_inverter_tasks import causal_rows,INPUTS

ROOT=Path(__file__).resolve().parents[1];O=ROOT/'results'
def main():
    checks=[]
    def check(name,value):
        checks.append(dict(check=name,passed=bool(value)))
        if not value:raise AssertionError(name)
    raw=pd.read_csv(O/'waveform_features.csv');d=pd.read_csv(O/'modeling_cohort.csv');q=pd.read_csv(O/'quarantined_captures.csv')
    f=pd.read_csv(O/'B_causal_features.csv');y=pd.read_csv(O/'B_future_targets.csv')
    task=json.loads((O/'inverter_task_cards.json').read_text());p=json.loads((O/'preparation_summary.json').read_text())
    key=['device_id','session_id','capture_index']
    check('source-capture identities form a disjoint complete retained/quarantined partition',len(d)+len(q)==len(raw) and not d.merge(q,on=key).shape[0] and not raw.duplicated(key).any())
    check('all retained time identities unique and contexts finite',not d.duplicated(['device_id','session_id','epoch']).any() and np.isfinite(d[INPUTS+['vce_on_median']].to_numpy()).all())
    check('check sessions excluded; four physical devices preserved',not d.session_id.str.contains('check').any() and d.device_id.nunique()==4)
    check('all source context predates capture and is not stale',((d.setting_epoch<=d.epoch)&d.setting_age_s.between(0,60)&np.isclose(d.epoch-d.setting_epoch,d.setting_age_s)).all())
    settings=pd.read_csv(O/'controller_settings.csv')
    matched=True
    for r in d.to_dict('records'):
        g=settings[(settings.device_id==r['device_id'])&(settings.session_id==r['session_id'])&(settings.epoch<=r['epoch'])].sort_values('epoch')
        last=g.iloc[-1]
        if not np.isclose(last.epoch,r['setting_epoch'],rtol=0,atol=1e-6) or any(not np.isclose(r['setting_'+k],last[k]) for k in ['supplyVoltage','gateVoltage','switchingFrequency','dutyCycle','highTemp']):matched=False;break
    check('settings independently rematched against original controller table',matched)
    check('feature lags are strictly historical; <=60-second gaps',((f.lag2_epoch<f.lag1_epoch)&(f.lag1_epoch<f.epoch)&((f.epoch-f.lag1_epoch)<=60)&((f.lag1_epoch-f.lag2_epoch)<=60)).all())
    check('future targets have declared measured horizons',((y.target_epoch>y.epoch)&y.actual_horizon_s.between(48,72)&np.isclose(y.target_epoch-y.epoch,y.actual_horizon_s)).all())
    independent=[]
    for r in y.to_dict('records'):
        candidates=d[(d.device_id==r['device_id'])&(d.session_id==r['session_id'])&d.epoch.between(r['epoch']+48,r['epoch']+72)]
        best=sorted(candidates.to_dict('records'),key=lambda x:(abs(x['epoch']-r['epoch']-60),x['epoch']))[0]
        independent.append(best['epoch']==r['target_epoch'] and np.isclose(best['vce_on_median'],r['target_vce_on']))
    check('targets independently matched to same-device same-session observed waveform',all(independent))
    # Future measurement corruption must leave all earlier causal inputs unchanged.
    original=causal_rows(d);cut=float(d.epoch.quantile(.5));mutated=d.copy()
    mutated.loc[mutated.epoch>cut,'vce_on_median']+=10000
    changed=causal_rows(mutated)
    check('changing future targets leaves earlier features unchanged',original[original.epoch<=cut].reset_index(drop=True).equals(changed[changed.epoch<=cut].reset_index(drop=True)))
    prefix=causal_rows(d[d.epoch<=cut])
    check('streaming prefix gives same causal features',original[original.epoch<=cut].reset_index(drop=True).equals(prefix.reset_index(drop=True)))
    check('all four fold roles exclude other roles physical identity',all(len(set(r[k] for k in ['test','calibration','tuning','fit']))==4 for r in task['outer_device_roles']))
    check('frozen task protocol hash matches',hashlib.sha256((O/'inverter_task_cards.json').read_bytes()).hexdigest()==p['task_cards_sha256'])
    check('candidate features exclude future target and unscaled current/temperature channels',not any(x in task['B']['inputs']+task['A']['inputs'] for x in ['target_vce_on','target_epoch','collectorEmitterCurrent','recorded_packageTemperature']))
    archive=ROOT/'data/raw/IGBTAgingData_04022009.zip';rawcheck=False
    if archive.exists():
        z=zipfile.ZipFile(archive);ok=True
        # A deterministic spread of actual source waveforms, not a second read of derived CSV.
        for session,g in d.groupby('session_id'):
            member=g.source_member.iloc[0];m=scipy.io.loadmat(io.BytesIO(z.read(member)),simplify_cells=True)['measurement'];tr=m['transient']
            for row in [g.iloc[0],g.iloc[-1]]:
                t=tr[int(row.capture_index)];a=t['timeDomain'];gate=np.asarray(a['gateEmitterVoltage']);vce=np.asarray(a['collectorEmitterVoltage'])
                expected=float(np.median(vce[gate>5]))
                ok=ok and np.isclose(expected,row.vce_on_median,rtol=1e-12) and float(t['timeEpoch'])==row.epoch
        check('fourteen endpoint indicators independently reread from seven original MAT sessions',ok);rawcheck=True
    result=dict(passed=sum(x['passed'] for x in checks),checks=checks,raw_waveform_spotcheck_executed=rawcheck,
        scope='Preparation integrity only. No model quality, fault detection performance or EV validation has been measured.')
    (O/'preparation_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
