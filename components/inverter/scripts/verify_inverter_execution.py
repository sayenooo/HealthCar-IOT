"""Independent numerical, temporal, interface and replay verification."""
from pathlib import Path
import json,hashlib,copy
import numpy as np
import pandas as pd
import joblib
from train_inverter_models import InverterAdapter,EpisodePolicy,predict,KEY,EXPECTED_CARD_SHA,CONTEXT

ROOT=Path(__file__).resolve().parents[1];O=ROOT/'results/models'
def main():
    checks=[]
    def check(name,value,fold=None):
        row=dict(check=name,passed=bool(value))
        if fold is not None:row['fold']=int(fold)
        checks.append(row)
        if not value:raise AssertionError(row)
    cohort=pd.read_csv(ROOT/'results/modeling_cohort.csv');f=pd.read_csv(ROOT/'results/B_causal_features.csv');target=pd.read_csv(ROOT/'results/B_future_targets.csv')
    b=f.merge(target,on=KEY,validate='one_to_one');cmp=pd.read_csv(O/'model_comparison.csv');pred=pd.read_csv(O/'heldout_predictions.csv');rep=pd.read_csv(O/'replay.csv')
    check('frozen pre-fit task cards unchanged',hashlib.sha256((ROOT/'results/inverter_task_cards.json').read_bytes()).hexdigest()==EXPECTED_CARD_SHA)
    # Recompute lagged features by grouped shift, independently from streaming code.
    ordered=cohort.sort_values(['device_id','session_id','epoch']).copy();gr=ordered.groupby(['device_id','session_id'])
    ordered['lag1']=gr.vce_on_median.shift(1);ordered['lag2']=gr.vce_on_median.shift(2)
    ordered['t1']=gr.epoch.shift(1);ordered['t2']=gr.epoch.shift(2)
    ok=((ordered.epoch-ordered.t1).between(1,60)&(ordered.t1-ordered.t2).between(1,60))
    expected=ordered[ok].merge(f,on=KEY,validate='one_to_one')
    check('all causal features independently rebuilt by vectorized lags',len(expected)==len(f) and np.allclose(expected.lag1,expected.vce_lag1) and np.allclose(expected.lag2,expected.vce_lag2) and np.allclose((expected.vce_on_median-expected.lag2)/(expected.epoch-expected.t2),expected.slope_per_s))
    check('each retained capture tested once and each B target tested once',len(pred[pred.task=='A'])==len(cohort) and len(pred[pred.task=='B'])==len(target) and not pred.duplicated(['task']+KEY).any())
    merged=pred.merge(rep,on=['task','fold']+KEY,validate='one_to_one',suffixes=('_offline','_replay'))
    check('all heldout estimates and interval limits match sequential replay',len(merged)==len(pred) and all(np.allclose(merged[k+'_offline'],merged[k+'_replay'],rtol=1e-10,atol=1e-10) for k in ['estimate','lower','upper']))
    for fold in range(1,5):
        art=joblib.load(O/f'inverter_fold{fold}.joblib');roles=art['roles']
        check('physical devices separated across four roles',len(set(roles[k] for k in ['fit','tuning','calibration','test']))==4,fold)
        for task,data,ycol in [('A',cohort,'vce_on_median'),('B',b,'target_vce_on')]:
            features=art['features_'+task];train=data[data.device_id.isin([roles['fit'],roles['tuning']])]
            fit=data[data.device_id==roles['fit']];tune=data[data.device_id==roles['tuning']]
            cal=data[data.device_id==roles['calibration']];test=data[data.device_id==roles['test']]
            scaler=art['all_'+task]['ridge']['model'].steps[0][1]
            check(task+' scaler mean/variance use only fit+tuning observations',np.allclose(scaler.mean_,train[features].mean().to_numpy()) and np.allclose(scaler.var_,train[features].var(ddof=0).to_numpy()) and scaler.n_samples_seen_==len(train),fold)
            from train_inverter_models import make_models
            initial=make_models(task,fit,features,ycol)
            rows=cmp[(cmp.fold==fold)&(cmp.task==task)]
            for row in rows.to_dict('records'):
                # Recompute errors directly, rather than using the training metric function.
                model=art['all_'+task][row['model']];p=predict(model,test);cal_p=predict(model,cal)
                errors=test[ycol].to_numpy()-p;sorted_res=np.sort(np.abs(cal[ycol].to_numpy()-cal_p))
                qi=sorted_res[int(np.ceil(.9*(len(sorted_res)-1)))]
                tune_mae=np.abs(tune[ycol].to_numpy()-predict(initial[row['model']],tune)).mean()
                check(task+' '+row['model']+' errors and calibration independently recomputed',np.isclose(np.abs(errors).mean(),row['test_mae']) and np.isclose(np.sqrt(np.mean(errors**2)),row['test_rmse']) and np.isclose(qi,row['threshold']) and np.isclose((np.abs(errors)<=qi).mean(),row['coverage']) and np.isclose(tune_mae,row['tuning_mae']),fold)
            order=list(initial);scores={r['model']:r['tuning_mae'] for r in rows.to_dict('records')};best=min(scores.values())
            locked=next(n for n in order if scores[n]<=best+1e-12)
            check(task+' chosen model is tuning-only argmin with fixed tie order',locked==art['selected_'+task]['name'],fold)
        testrows=cohort[cohort.device_id==roles['test']].sort_values(['session_id','epoch']).to_dict('records')
        adapter=InverterAdapter(art);full=[adapter.step(row) for row in testrows]
        prefix=InverterAdapter(art);mid=len(testrows)//2
        check('prefix replay reproduces all earlier decisions',full[:mid]==[prefix.step(r) for r in testrows[:mid]],fold)
        mutated=copy.deepcopy(testrows)
        for row in mutated[mid:]:row['vce_on_median']+=1000
        other=InverterAdapter(art);changed=[other.step(r) for r in mutated]
        check('future measurement corruption cannot alter past replay decisions',full[:mid]==changed[:mid],fold)
        row=testrows[0]
        for label,change in [('missing',lambda r:r.pop(art['features_A'][0])),('nan',lambda r:r.update({art['features_A'][0]:np.nan})),('stale',lambda r:r.update(setting_epoch=r['epoch']-61)),('future_context',lambda r:r.update(setting_epoch=r['epoch']+1)),('unsupported_waveform',lambda r:r.update(switching_capture=False)),('wrong_device',lambda r:r.update(device_id='OTHER'))]:
            bad=row.copy();change(bad);ans=InverterAdapter(art).step(bad)
            check(label+' input produces abstention for both tasks',all(v['status']=='insufficient_data' for v in ans.values()),fold)
        adapter=InverterAdapter(art);adapter.step(row);dupe=adapter.step(row)
        earlier=row.copy();earlier['epoch']-=1
        check('duplicate and reversed clocks are rejected',dupe['A']['reason']=='non_increasing_time' and adapter.step(earlier)['A']['reason']=='non_increasing_time',fold)
        group=next(g for _,g in cohort[cohort.device_id==roles['test']].groupby('session_id') if len(g)>=4)
        r=group.sort_values('epoch').iloc[:3].to_dict('records');ad=InverterAdapter(art)
        for x in r:ad.step(x)
        gap=r[-1].copy();gap['epoch']+=61;gap['setting_epoch']=gap['epoch']-1
        new=ad.step(gap)
        check('long time gap clears forecasting history',new['A']['status']=='scored' and new['B']['reason']=='insufficient_valid_history',fold)
        new_session=r[-1].copy();new_session['session_id']='new_session';new_session['epoch']+=1;new_session['setting_epoch']=new_session['epoch']-1
        check('new session cannot inherit previous session lags',ad.step(new_session)['B']['reason']=='insufficient_valid_history',fold)
        episode=EpisodePolicy('two_consecutive');dummy=row.copy();dummy['epoch']=100
        one=episode.step(dummy,True);dummy['epoch']=123;two=episode.step(dummy,True)
        dummy['epoch']=146;three=episode.step(dummy,False);dummy['epoch']=169;four=episode.step(dummy,False)
        check('two flags spanning >=20s trigger; two normals close episode',not one['notification'] and two['notification'] and three['episode_active'] and not four['episode_active'],fold)
        dummy['epoch']=192;episode.step(dummy,True);dummy['epoch']=215;suppressed=episode.step(dummy,True)
        dummy['epoch']=238;episode.step(dummy,True);dummy['epoch']=261;notice=episode.step(dummy,True)
        check('cooldown suppresses and then allows sustained new-episode notification',not suppressed['notification'] and notice['notification'],fold)
    # Shared contract validated against an explicit schema; sibling projects optional.
    keys=set('asset_id source_id asset_type component task time_basis as_of target horizon horizon_unit observed estimate unit interval data_quality model model_version review notification recommendation evidence_domain fault_probability'.split())
    events=[json.loads(x) for x in (O/'inverter_events.jsonl').read_text().splitlines()]
    check('all 1244 events satisfy exact 22-field common schema',len(events)==2*len(cohort) and all(set(x)==keys for x in events))
    check('all events retain lab identity; never assign failure probability',all(x['asset_id'].startswith('NASA_IGBT_Device') and x['asset_type']=='laboratory_power_semiconductor' and x['component']=='inverter' and x['fault_probability'] is None for x in events))
    check('future observed values unavailable at emission; notifications require current review',all((x['task']!='future_vce_indicator' or x['observed'] is None) and (not x['notification'] or x['review']) for x in events))
    check('insufficient-history events have no estimate or interval',sum(x['estimate'] is None for x in events)==48 and all(x['interval'] is None and not x['notification'] for x in events if x['estimate'] is None))
    for name,path in [('battery','healthcar_battery_execution/results/healthcar_battery_events.jsonl'),('motor','healthcar_motor_execution/results/models/motor_events.jsonl')]:
        p=ROOT.parent/path
        if p.exists():check(name+' common contract agrees with independently saved sibling event',set(json.loads(p.read_text().splitlines()[0]))==keys)
    # Descriptive error analysis; never feeds back into model choice.
    transitions=[]
    for row in pred[pred.task=='B'].merge(target,on=KEY,validate='one_to_one').to_dict('records'):
        now=cohort[(cohort.device_id==row['device_id'])&(cohort.session_id==row['session_id'])&(cohort.epoch==row['epoch'])].iloc[0]
        future=cohort[(cohort.device_id==row['device_id'])&(cohort.session_id==row['session_id'])&(cohort.epoch==row['target_epoch'])].iloc[0]
        change=any(now[k]!=future[k] for k in CONTEXT)
        transitions.append(dict(device_id=row['device_id'],session_id=row['session_id'],epoch=row['epoch'],future_setting_change=bool(change),absolute_error=abs(row['observed']-row['estimate'])))
    pd.DataFrame(transitions).to_csv(O/'B_setting_transition_errors.csv',index=False)
    a=pred[pred.task=='A'].copy();a['absolute_error']=(a.observed-a.estimate).abs();a['signed_residual']=a.observed-a.estimate
    a=a.merge(rep[rep.task=='A'][KEY+['flag','notification']],on=KEY,validate='one_to_one');a.to_csv(O/'A_residual_analysis.csv',index=False)
    rates=[]
    for dev,g in cohort.groupby('device_id'):
        duration=sum(x.epoch.max()-x.epoch.min() for _,x in g.groupby('session_id'))
        count=int(rep[(rep.task=='A')&(rep.device_id==dev)].notification.sum())
        rates.append(dict(device_id=dev,notifications=count,observed_session_hours=duration/3600,notifications_per_hour=count/(duration/3600)))
    pd.DataFrame(rates).to_csv(O/'A_heldout_notification_burden.csv',index=False)
    check('matched B horizons equal the declared 48--72 second window',target.actual_horizon_s.between(48,72).all())
    result=dict(passed=sum(r['passed'] for r in checks),checks=checks,preparation_checks=14,scope='Numerical reproducibility and replay integrity; not proof of EV diagnostic validity.')
    (O/'verification_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));pd.DataFrame(checks).to_csv(O/'verification_checks.csv',index=False)
    print(json.dumps(dict(passed=result['passed'],preparation_checks=14,events=len(events),B_actual_horizon_s=target.actual_horizon_s.describe().to_dict()),indent=2))
if __name__=='__main__':main()
