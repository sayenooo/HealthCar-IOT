"""Execute the frozen four-device protocol; test scores never choose models."""
from pathlib import Path
import json,hashlib,math
import numpy as np
import pandas as pd
import joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from prepare_inverter_tasks import causal_rows

ROOT=Path(__file__).resolve().parents[1];O=ROOT/'results/models'
CARDS=ROOT/'results/inverter_task_cards.json'
EXPECTED_CARD_SHA='29373899e79fcc7d5493ef7242e52bd531f46866904d4edf5fb2e859994c04ca'
CONTEXT=['setting_supplyVoltage','setting_gateVoltage','setting_highTemp','setting_switchingFrequency','setting_dutyCycle']
KEY=['device_id','session_id','epoch','capture_index']
def dump(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def metric(y,p):
    e=np.asarray(y)-np.asarray(p)
    return dict(mae=float(np.mean(np.abs(e))),rmse=float(np.sqrt(np.mean(e**2))))
def q90(residual):return float(np.quantile(np.abs(residual),.90,method='higher'))
def make_models(task,d,features,target):
    if task=='A':names=['median','ridge','random_forest']
    else:names=['persistence','trend','ridge','random_forest']
    out={}
    for name in names:
        b=dict(name=name,features=features,task=task,model=None)
        if name=='median':b['constant']=float(d[target].median())
        if name=='ridge':b['model']=make_pipeline(StandardScaler(),Ridge(alpha=1))
        if name=='random_forest':b['model']=RandomForestRegressor(n_estimators=200,min_samples_leaf=10,random_state=19,n_jobs=1)
        if b['model'] is not None:b['model'].fit(d[features],d[target])
        out[name]=b
    return out
def predict(bundle,d):
    if bundle['name']=='median':return np.repeat(bundle['constant'],len(d))
    if bundle['name']=='persistence':return d.vce_now.to_numpy(float)
    if bundle['name']=='trend':return (d.vce_now+60*d.slope_per_s).to_numpy(float)
    return bundle['model'].predict(d[bundle['features']])

class EpisodePolicy:
    """Research notification policy. No true-fault labels or driver actions."""
    def __init__(self,name):self.name=name;self.states={}
    def step(self,row,flag):
        key=(row['device_id'],row['session_id']);now=float(row['epoch'])
        cfg=tuple(row[k] for k in CONTEXT)
        s=self.states.setdefault(key,dict(last=None,cfg=None,hist=[],normal=0,active=False,notified=False,last_notice=None,episode=0))
        if s['last'] is None or not 0<now-s['last']<=60 or cfg!=s['cfg']:
            s.update(hist=[],normal=0,active=False,notified=False)
        s['last']=now;s['cfg']=cfg
        s['hist'].append((now,bool(flag)));s['hist']=s['hist'][-3:]
        s['normal']=0 if flag else s['normal']+1
        if s['normal']>=2:s.update(active=False,notified=False)
        if self.name=='single':trigger=bool(flag)
        else:
            h=s['hist'] if self.name=='two_of_three' else s['hist'][-2:]
            positives=[t for t,f in h if f]
            trigger=bool(flag and len(positives)>=2 and now-positives[0]>=20)
        if trigger and not s['active']:
            s['active']=True;s['notified']=False;s['episode']+=1
        notice=bool(s['active'] and flag and not s['notified'] and (s['last_notice'] is None or now-s['last_notice']>=120))
        if notice:s['notified']=True;s['last_notice']=now
        return dict(notification=notice,episode_active=bool(s['active']),episode_id=int(s['episode']))

def choose_episode_policy(bundle,tune,target):
    yp=predict(bundle,tune);q=q90(tune[target].to_numpy()-yp)
    duration=float(sum(g.epoch.max()-g.epoch.min() for _,g in tune.groupby('session_id')))
    rows=tune.copy();rows['flag']=np.abs(rows[target]-yp)>q
    result=[]
    for name in ['single','two_of_three','two_consecutive']:
        policy=EpisodePolicy(name);notices=0
        for r in rows.sort_values(['session_id','epoch']).to_dict('records'):notices+=policy.step(r,r['flag'])['notification']
        rate=3600*notices/duration if duration else 0
        result.append(dict(policy=name,tuning_notifications=notices,tuning_notices_per_hour=rate,tuning_threshold=q,budget_met=rate<=6))
    chosen=next((r['policy'] for r in result if r['budget_met']),'two_consecutive')
    return chosen,result

def validate_row(row,features):
    try:
        vals=np.array([row[k] for k in features],float)
        now=float(row['epoch']);setting=float(row['setting_epoch']);observed=float(row['vce_on_median'])
        if not np.isfinite(vals).all() or not np.isfinite([now,setting,observed]).all():return 'missing_or_nonfinite'
        if not 0<=now-setting<=60:return 'stale_or_future_context'
        if not row.get('switching_capture',False):return 'no_supported_waveform_region'
    except (KeyError,ValueError,TypeError):return 'missing_or_invalid_input'
    return None

class InverterAdapter:
    """Causal CSV replay on the pre-audited cohort; fold-specific lab models."""
    def __init__(self,artifact):
        self.a=artifact;self.hist={};self.episodes=EpisodePolicy(artifact['episode_policy']);self.last={}
    def step(self,row):
        bad=validate_row(row,self.a['features_A']);key=(row.get('device_id'),row.get('session_id'))
        if row.get('device_id')!=self.a['roles']['test']:bad='wrong_physical_device_for_fold'
        try:
            now=float(row['epoch'])
            if key in self.last and now<=self.last[key]:bad='non_increasing_time'
        except (KeyError,ValueError,TypeError):bad='invalid_time'
        if bad:return dict(A=dict(status='insufficient_data',reason=bad),B=dict(status='insufficient_data',reason=bad))
        self.last[key]=now
        pa=float(predict(self.a['selected_A'],pd.DataFrame([row]))[0]);qa=self.a['q_A'];observed=float(row['vce_on_median'])
        flag=abs(observed-pa)>qa;ep=self.episodes.step(row,flag)
        a=dict(status='scored',estimate=pa,observed=observed,lower=pa-qa,upper=pa+qa,residual=observed-pa,flag=bool(flag),**ep)
        hist=self.hist.setdefault(key,[])
        if hist and not 0<now-hist[-1]['epoch']<=60:hist.clear()
        hist.append(row.copy());hist[:]=hist[-3:]
        if len(hist)<3:return dict(A=a,B=dict(status='insufficient_data',reason='insufficient_valid_history'))
        first,previous,current=hist
        fb={k:current[k] for k in self.a['features_A']}
        fb.update(vce_now=current['vce_on_median'],vce_lag1=previous['vce_on_median'],vce_lag2=first['vce_on_median'],slope_per_s=(current['vce_on_median']-first['vce_on_median'])/(current['epoch']-first['epoch']))
        pb=float(predict(self.a['selected_B'],pd.DataFrame([fb]))[0]);qb=self.a['q_B']
        return dict(A=a,B=dict(status='scored',estimate=pb,lower=pb-qb,upper=pb+qb,features=fb))

def event(row,res,task,artifact,session_start):
    valid=res['status']=='scored';is_a=task=='A'
    review=bool(res.get('flag',False)) if is_a else False
    interval=None if not valid else dict(lower=res['lower'],upper=res['upper'],nominal_coverage=.9,method='heldout_device_empirical_absolute_residual_quantile',guaranteed=False)
    if not valid:recommendation='Недостаточно данных: дождаться корректных измерений и истории.'
    elif review:recommendation='Стендовое отклонение Vce: проверить режим и измерительную цепь; при повторении исследовать элемент. Диагноз EV не установлен.'
    elif is_a:recommendation='Продолжить наблюдение стендового индикатора; отсутствие отклонения не доказывает исправность.'
    else:recommendation='Сопоставить прогноз с последующим измерением стендового Vce; решение о ремонте EV из этого прогноза не следует.'
    return dict(asset_id='NASA_IGBT_'+row['device_id'],source_id=row['source_member'],asset_type='laboratory_power_semiconductor',component='inverter',
        task='conditional_vce_monitoring' if is_a else 'future_vce_indicator',time_basis='session_elapsed_seconds',as_of=float(row['epoch']-session_start),
        target='on_region_vce_median',horizon=0 if is_a else 60,horizon_unit='seconds',observed=float(row['vce_on_median']) if is_a else None,
        estimate=res.get('estimate'),unit='V_source_recorded',interval=interval,data_quality='valid_pre_audited_capture' if valid else res['reason'],
        model=artifact['selected_A' if is_a else 'selected_B']['name'],model_version='inverter_execution_v1_fold'+str(artifact['fold']),
        review=review,notification=bool(res.get('notification',False)) if is_a else False,recommendation=recommendation,
        evidence_domain='NASA accelerated thermally overstressed IGBT; not EV inverter validation',fault_probability=None)

def main():
    O.mkdir(parents=True, exist_ok=True)
    assert hashlib.sha256(CARDS.read_bytes()).hexdigest()==EXPECTED_CARD_SHA,'Frozen task cards changed.'
    cards=json.loads(CARDS.read_text());fa=cards['A']['inputs'];fb=cards['B']['inputs']
    # Written before any candidate fit or test evaluation.
    protocol=dict(task_cards_sha256=EXPECTED_CARD_SHA,model_selection='Tuning MAE only; absolute ties within 1e-12 prefer earlier, simpler candidate.',
        model_orders=dict(A=['median','ridge','random_forest'],B=['persistence','trend','ridge','random_forest']),
        refit='All candidates on fit+tuning; calibration and test excluded from fit/scaling.',
        intervals='np.quantile(abs(calibration residual), .9, method=higher); empirical, no independence guarantee.',
        trend='Frozen slope_per_s: first-to-third observed change / elapsed seconds; extrapolate nominal 60 seconds.',
        episodes=dict(candidates=['single','two_of_three','two_consecutive'],tuning_budget_notices_per_hour=6,cooldown_s=120,min_repeat_span_s=20,
            close_after_normal_captures=2,reset_on='session, >60s gap, or changed controller configuration',
            selection='Least restrictive passing tuning budget; if none, two_consecutive and mark unmet. Threshold from fit-only model tuning residuals, final q from separate calibration device.',
            interpretation='Unlabelled research notification burden; not a false-alarm target.'),
        scoring='A 622 retained captures. B matched 526 targets; replay forecasts every eligible three-record prefix, including 48 whose subsequent target is unavailable.',
        exclusions_are_retrospective_QC=True,production_validation=False)
    dump(O/'execution_protocol.json',protocol)
    a=pd.read_csv(ROOT/'results/modeling_cohort.csv');f=pd.read_csv(ROOT/'results/B_causal_features.csv');t=pd.read_csv(ROOT/'results/B_future_targets.csv')
    b=f.merge(t,on=KEY,validate='one_to_one')
    comparison=[];selections=[];predictions=[];replay=[];events=[];policies=[];checks=[]
    for roles in cards['outer_device_roles']:
        fold=roles['fold'];parts={task:{k:d[d.device_id==roles[k]].copy() for k in ['fit','tuning','calibration','test']} for task,d in [('A',a),('B',b)]}
        artifact=dict(fold=fold,roles=roles,features_A=fa,features_B=fb,protocol_sha256=hashlib.sha256((O/'execution_protocol.json').read_bytes()).hexdigest())
        for task,target,features in [('A','vce_on_median',fa),('B','target_vce_on',fb)]:
            s=parts[task];models=make_models(task,s['fit'],features,target)
            tuning={n:metric(s['tuning'][target],predict(m,s['tuning']))['mae'] for n,m in models.items()}
            order=list(models)
            def best(names):
                m=min(tuning[n] for n in names);return next(n for n in names if tuning[n]<=m+1e-12)
            selected=best(order);base=best(order[:2]);ml=best(order[2:] if task=='A' else order[2:])
            if task=='A':
                chosen,records=choose_episode_policy(models[selected],s['tuning'],target)
                artifact['episode_policy']=chosen
                policies.extend(dict(fold=fold,chosen=r['policy']==chosen,**r) for r in records)
            final=make_models(task,pd.concat([s['fit'],s['tuning']],ignore_index=True),features,target)
            artifact['all_'+task]=final;artifact['selected_'+task]=final[selected]
            for name,model in final.items():
                calpred=predict(model,s['calibration']);q=q90(s['calibration'][target].to_numpy()-calpred)
                test=s['test'];yp=predict(model,test);truth=test[target].to_numpy()
                m=metric(truth,yp);coverage=float(np.mean(np.abs(truth-yp)<=q))
                comparison.append(dict(task=task,fold=fold,test_device=roles['test'],model=name,selected=name==selected,best_tuning_baseline=name==base,best_tuning_ml=name==ml,
                    tuning_mae=tuning[name],test_mae=m['mae'],test_rmse=m['rmse'],coverage=coverage,interval_width=2*q,threshold=q,n_test=len(test),
                    n_fit=len(s['fit']),n_tuning=len(s['tuning']),n_calibration=len(s['calibration'])))
                if name==selected:
                    artifact['q_'+task]=q
                    for row,estimate,observed in zip(test.to_dict('records'),yp,truth):
                        predictions.append(dict(task=task,fold=fold,model=name,**{k:row[k] for k in KEY},observed=float(observed),estimate=float(estimate),lower=float(estimate-q),upper=float(estimate+q),
                            actual_horizon_s=0 if task=='A' else row['actual_horizon_s'],setting_highTemp=row['setting_highTemp'],setting_supplyVoltage=row['setting_supplyVoltage']))
            selections.append(dict(task=task,fold=fold,test_device=roles['test'],selected=selected,baseline=base,ml=ml))
        joblib.dump(artifact,O/f'inverter_fold{fold}.joblib')
        adapter=InverterAdapter(artifact);test=parts['A']['test'].sort_values(['session_id','epoch']);starts=test.groupby('session_id').epoch.min().to_dict()
        for row in test.to_dict('records'):
            result=adapter.step(row)
            for task,res in result.items():
                rr=dict(task=task,fold=fold,**{k:row[k] for k in KEY},status=res['status'],estimate=res.get('estimate'),lower=res.get('lower'),upper=res.get('upper'),
                    flag=res.get('flag'),notification=res.get('notification',False),episode_active=res.get('episode_active',False),episode_id=res.get('episode_id'),reason=res.get('reason'))
                replay.append(rr);events.append(event(row,res,task,artifact,starts[row['session_id']]))
        print('Fold',fold,'heldout',roles['test'],'A',artifact['selected_A']['name'],'B',artifact['selected_B']['name'],'episode',artifact['episode_policy'],flush=True)
    cmp=pd.DataFrame(comparison);pred=pd.DataFrame(predictions);rep=pd.DataFrame(replay)
    cmp.to_csv(O/'model_comparison.csv',index=False);pred.to_csv(O/'heldout_predictions.csv',index=False);rep.to_csv(O/'replay.csv',index=False)
    pd.DataFrame(selections).to_csv(O/'model_selection.csv',index=False);pd.DataFrame(policies).to_csv(O/'episode_policy_tuning.csv',index=False)
    with (O/'inverter_events.jsonl').open('w') as out:
        for e in events:out.write(json.dumps(e,ensure_ascii=False,allow_nan=False)+'\n')
    regime=[]
    for task,g in pred.groupby('task'):
        for col in ['setting_highTemp','setting_supplyVoltage']:
            for value,x in g.groupby(col):
                perdev=[metric(z.observed,z.estimate)['mae'] for _,z in x.groupby('device_id')]
                regime.append(dict(task=task,context=col,value=value,n=len(x),devices=x.device_id.nunique(),device_balanced_mae=float(np.mean(perdev)),
                    pooled_coverage=float(((x.observed>=x.lower)&(x.observed<=x.upper)).mean())))
    pd.DataFrame(regime).to_csv(O/'by_regime.csv',index=False)
    summary={}
    for task,g in cmp.groupby('task'):
        selected=g[g.selected];baseline=g[g.best_tuning_baseline];ml=g[g.best_tuning_ml]
        summary[task]=dict(mean_device_selected_mae=float(selected.test_mae.mean()),mean_device_baseline_mae=float(baseline.test_mae.mean()),mean_device_ml_mae=float(ml.test_mae.mean()),
            relative_selected_vs_baseline=float(selected.test_mae.mean()/baseline.test_mae.mean()-1),mean_device_coverage=float(selected.coverage.mean()),
            mean_device_interval_width=float(selected.interval_width.mean()),n_test_total=int(selected.n_test.sum()),selected_by_fold=selected[['test_device','model']].to_dict('records'))
    summary.update(status='RESEARCH_EXPERIMENTS_EXECUTED_PENDING_INDEPENDENT_VERIFICATION',events=len(events),replay_forecasts=int(((rep.task=='B')&(rep.status=='scored')).sum()),
        B_criterion_met=summary['B']['relative_selected_vs_baseline']<=-.05,A_notifications=int(rep[rep.task=='A'].notification.sum()),
        caveats=['Only four physical IGBTs; repeated outer folds share training devices, not independent repetitions.',
            'Voltage indicator forecast is not established aging severity, failure risk or RUL.',
            'Retrospective, pre-audited CSV replay; not real-time hardware or EV validation.'])
    dump(O/'execution_summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
