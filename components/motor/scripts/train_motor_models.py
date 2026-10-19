"""Execute frozen MOTOR-A/B protocols on complete fixed cohorts.

No random recording/window splits. Test bearings are excluded from fitting,
tuning, scaling and threshold/interval calibration in their outer fold.
"""
from pathlib import Path
import json,hashlib,time
import numpy as np,pandas as pd,joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
from sklearn.metrics import f1_score,recall_score,confusion_matrix,mean_absolute_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/models';OUT.mkdir(exist_ok=True)
CARDS=json.loads((ROOT/'results/motor_task_cards.json').read_text())
CHECKS=[]
def check(name,value,**context):
    assert bool(value),(name,context)
    CHECKS.append(dict(check=name,passed=True,**context))
def dump(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False,default=str),encoding='utf8')
def weights(d):return (1/d.groupby('bearing_id').bearing_id.transform('size')).to_numpy(float)
def f1(d,p):return float(f1_score(d.label,p,labels=[0,1],average='macro',sample_weight=weights(d),zero_division=0))
def candidates_a(d,features,rms_feature):
    y=d.label.to_numpy(int)
    sign=1. if d.loc[d.label==1,rms_feature].median()>=d.loc[d.label==0,rms_feature].median() else -1.
    threshold=sign*float(np.mean([d.loc[d.label==0,rms_feature].median(),d.loc[d.label==1,rms_feature].median()]))
    result={
      'majority':dict(model=None,constant=int(np.mean(y)>.5),default=.5),
      'rms_threshold':dict(model=None,feature=rms_feature,sign=sign,default=threshold),
      'logistic':dict(model=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',max_iter=2000,random_state=2026)),default=.5),
      'svm':dict(model=make_pipeline(StandardScaler(),SVC(C=1,kernel='rbf',class_weight='balanced')),default=0.),
      'random_forest':dict(model=RandomForestClassifier(n_estimators=200,min_samples_leaf=3,max_features='sqrt',class_weight='balanced',random_state=2026,n_jobs=1),default=.5)}
    for name,bundle in result.items():
        bundle['name']=name;bundle['features']=features
        if bundle['model'] is not None:bundle['model'].fit(d[features],y)
    return result
def scores_a(bundle,d):
    name=bundle['name'];m=bundle['model']
    if name=='majority':return np.full(len(d),bundle['constant'],float)
    if name=='rms_threshold':return bundle['sign']*d[bundle['feature']].to_numpy(float)
    if name=='svm':return m.decision_function(d[bundle['features']])
    return m.predict_proba(d[bundle['features']])[:,1]
def calibrate_a(bundle,d):
    if bundle['name']=='majority':return bundle['default']
    score=scores_a(bundle,d);values=np.unique(score)
    thresholds=np.r_[values[0]-1e-9,(values[:-1]+values[1:])/2,values[-1]+1e-9]
    return float(max(thresholds,key=lambda t:(f1(d,(score>=t).astype(int)),t)))

def infer_a(artifact,row):
    bundle=artifact['bundle'];features=bundle['features']
    try:x=np.asarray([row[k] for k in features],float)
    except (KeyError,TypeError,ValueError):return dict(status='insufficient_data',score=None,prediction=None)
    if not np.isfinite(x).all():return dict(status='insufficient_data',score=None,prediction=None)
    score=float(scores_a(bundle,pd.DataFrame([row]))[0])
    return dict(status='scored',score=score,prediction=int(score>=artifact['threshold']))

def monitor_a():
    data=pd.read_csv(ROOT/'results/full_ingestion/paderborn_features.csv')
    check('A_full_fixed_cohort',900<=len(data)<=960 and data.bearing_id.nunique()==12)
    allfeatures=[x for x in data if x.startswith(('phase_current_','vibration_1_'))]
    context=['nominal_rpm','nominal_torque_nm','nominal_force_n']
    branches={'currents':[x for x in allfeatures if x.startswith('phase_current_')]+context,
              'vibration':[x for x in allfeatures if x.startswith('vibration_1_')]+context,
              'fusion':allfeatures+context}
    comparison=[];predictions=[];selected_rows=[];events=[]
    for fold,roles in enumerate(CARDS[0]['split'],1):
        sets=[set(v) for v in roles.values()]
        check('A_disjoint_roles',sum(map(len,sets))==len(set.union(*sets)),fold=fold)
        parts={k:data[data.bearing_id.isin(v)].copy() for k,v in roles.items()}
        for branch,feat in branches.items():
            rms='vibration_1_centered_rms' if branch!='currents' else 'phase_current_1_centered_rms'
            models=candidates_a(parts['fit'],feat,rms)
            tune={k:f1(parts['tuning'],scores_a(v,parts['tuning'])>=v['default']) for k,v in models.items()}
            order=['majority','rms_threshold','logistic','svm','random_forest']
            baseline=max(order[:3],key=lambda k:(tune[k],-order.index(k)))
            ml=max(order[3:],key=lambda k:(tune[k],-order.index(k)))
            selected=max(order,key=lambda k:(tune[k],-order.index(k)))
            refit=pd.concat([parts['fit'],parts['tuning']],ignore_index=True)
            final=candidates_a(refit,feat,rms)
            test=parts['test'];cal=parts['calibration']
            locked={}
            for name,bundle in final.items():
                threshold=calibrate_a(bundle,cal);locked[name]=threshold
                score=scores_a(bundle,test);yp=(score>=threshold).astype(int)
                comparison.append(dict(fold=fold,branch=branch,model=name,tuning_macro_f1=tune[name],test_macro_f1=f1(test,yp),
                    test_damage_recall=float(recall_score(test.label,yp,sample_weight=weights(test),zero_division=0)),
                    threshold=threshold,selected=name==selected,best_tuning_baseline=name==baseline,best_tuning_ml=name==ml))
            bundle=final[selected];threshold=locked[selected]
            artifact=dict(bundle=bundle,threshold=threshold,roles=roles,branch=branch)
            joblib.dump(artifact,OUT/f'A_fold{fold}_{branch}.joblib')
            batch=scores_a(bundle,test);stream=[]
            # Replay original records in source time order within each object.
            ordered=test.copy();ordered['source_time']=pd.to_datetime(ordered.source_datetime,format='%d.%m.%Y %H:%M:%S',errors='raise')
            ordered=ordered.sort_values(['bearing_id','source_time','source_member'])
            episode_state={};last_clock={};last_notice={};lookup={}
            for row in ordered.to_dict('records'):
                now=pd.Timestamp(row['source_time']);key=(row['bearing_id'],row['condition_id'])
                inference=infer_a(artifact,row);check_status=inference['status']
                assert check_status=='scored'
                score=inference['score'];flag=bool(inference['prediction'])
                history=episode_state.setdefault(key,[])
                previous=last_clock.get(key)
                gap=None if previous is None else (now-previous).total_seconds()
                if gap is None or gap<=0 or gap>30:history.clear()
                history.append(flag);history[:]=history[-3:];last_clock[key]=now
                last=last_notice.get(key)
                notification=bool(flag and len(history)>=2 and sum(history)>=2 and (last is None or (now-last).total_seconds()>=60))
                if notification:last_notice[key]=now
                lookup[row['source_member']]=score
                predictions.append(dict(fold=fold,branch=branch,bearing_id=row['bearing_id'],condition_id=row['condition_id'],
                    source_member=row['source_member'],source_datetime=row['source_datetime'],label=row['label'],score=score,threshold=threshold,
                    prediction=int(flag),notification=notification,selected_model=selected))
                if branch=='fusion':
                    events.append(dict(asset_id='PADERBORN_'+row['bearing_id'],source_id=row['source_member'],asset_type='laboratory_drive_bearing',
                        component='motor',task='bearing_condition_monitoring',time_basis='source_measurement_datetime',as_of=str(now),
                        horizon=0,horizon_unit='seconds',estimate='damaged_state' if flag else 'healthy_state',
                        score=score,score_interpretation='model decision score; not calibrated future-failure probability',
                        data_quality='valid_completed_4s_record',model=selected,model_version='motor_execution_v1',
                        review=flag,notification=notification,fault_probability=None,
                        recommendation='Review repeated evidence of bearing damage in the tested drive system.' if flag else 'No damaged-state classification for this record; scope remains the laboratory drive system.'))
            replay=np.array([lookup[x] for x in test.source_member]);check('A_batch_equals_record_replay',np.allclose(replay,batch,atol=1e-10),fold=fold,branch=branch)
            # Missing inference features must cause abstention before the estimator.
            bad=test.iloc[[0]].copy();bad.loc[bad.index[0],feat[0]]=np.nan
            check('A_missing_input_abstains',infer_a(artifact,bad.iloc[0].to_dict())['status']=='insufficient_data',fold=fold,branch=branch)
            selected_rows.append(dict(fold=fold,branch=branch,selected_model=selected,best_baseline=baseline,best_ml=ml))
            print('A trained',fold,branch,selected,flush=True)
    cmp=pd.DataFrame(comparison);pred=pd.DataFrame(predictions)
    cmp.to_csv(OUT/'A_model_comparison.csv',index=False);pred.to_csv(OUT/'A_heldout_replay.csv',index=False)
    pd.DataFrame(selected_rows).to_csv(OUT/'A_selection.csv',index=False)
    report=[]
    for branch,g in pred.groupby('branch'):
        check('A_each_record_tested_once',len(g)==len(data) and not g.source_member.duplicated().any(),branch=branch)
        for regime,x in g.groupby('condition_id'):
            report.append(dict(branch=branch,condition=regime,n=len(x),macro_f1=f1(x,x.prediction),damage_recall=float(recall_score(x.label,x.prediction,sample_weight=weights(x))),notifications=int(x.notification.sum())))
        report.append(dict(branch=branch,condition='ALL',n=len(g),macro_f1=f1(g,g.prediction),damage_recall=float(recall_score(g.label,g.prediction,sample_weight=weights(g))),notifications=int(g.notification.sum())))
        cm=confusion_matrix(g.label,g.prediction,labels=[0,1],sample_weight=weights(g))
        pd.DataFrame(cm,index=['healthy','damaged'],columns=['pred_healthy','pred_damaged']).to_csv(OUT/f'A_{branch}_bearing_balanced_confusion.csv')
    pd.DataFrame(report).to_csv(OUT/'A_by_regime.csv',index=False)
    return dict(summary=report,comparison=cmp.to_dict('records'),events=events)

BASE_B=['horizontal_centered_rms','vertical_centered_rms','horizontal_kurtosis','vertical_kurtosis','horizontal_crest_factor','vertical_crest_factor']
FEATURES_B=BASE_B+[f'{axis}_log_rms_lag{lag}' for axis in ['horizontal','vertical'] for lag in [1,3,5]]+[f'{axis}_log_rms_slope50s' for axis in ['horizontal','vertical']]+[f'{axis}_log_rms_std6' for axis in ['horizontal','vertical']]+['rpm','force_n']
def prefix_features(history):
    if len(history)<6:return None
    rows=history[-6:];now=rows[-1]
    try:
        values=np.asarray([[r[k] for k in BASE_B+['rpm','force_n','elapsed_s']] for r in rows],float)
    except (KeyError,TypeError,ValueError):return None
    if not np.isfinite(values).all() or (values[:,:2]<=0).any():return None
    answer={k:float(now[k]) for k in BASE_B+['rpm','force_n']}
    if not np.allclose(np.diff([r['elapsed_s'] for r in rows]),10,atol=.01):return None
    for axis in ['horizontal','vertical']:
        y=np.log1p([r[axis+'_centered_rms'] for r in rows])
        for lag in [1,3,5]:answer[f'{axis}_log_rms_lag{lag}']=float(y[-1-lag])
        answer[axis+'_log_rms_slope50s']=float((y[-1]-y[-6])/50)
        answer[axis+'_log_rms_std6']=float(np.std(y,ddof=1))
    return answer
def build_b_samples(data):
    rows=[]
    for bearing,g in data.groupby('bearing_id',sort=True):
        hist=[];g=g.sort_values('elapsed_s');future=g.set_index('elapsed_s').horizontal_centered_rms
        for row in g.to_dict('records'):
            hist.append(row);f=prefix_features(hist)
            if f is None:continue
            t=float(row['elapsed_s']);target=t+300
            if target not in future.index:continue
            rows.append(dict(bearing_id=bearing,elapsed_s=t,target_time_s=target,
                target_log_rms=float(np.log1p(future.loc[target])),now_log_rms=float(np.log1p(row['horizontal_centered_rms'])),**f))
    return pd.DataFrame(rows)
def fit_b(name,d):
    if name in ['persistence','local_trend']:return None
    model=make_pipeline(StandardScaler(),Ridge(alpha=10)) if name=='ridge' else RandomForestRegressor(n_estimators=160,min_samples_leaf=5,max_features=.8,random_state=2026,n_jobs=1)
    model.fit(d[FEATURES_B],d.target_log_rms);return model
def score_b(name,model,d):
    if name=='persistence':p=d.now_log_rms.to_numpy(float)
    elif name=='local_trend':p=d.now_log_rms.to_numpy(float)+300*d.horizontal_log_rms_slope50s.to_numpy(float)
    else:p=model.predict(d[FEATURES_B])
    return np.maximum(0,np.asarray(p,float))

def predict_b():
    raw=pd.read_csv(ROOT/'results/full_ingestion/pronostia_features.csv');data=build_b_samples(raw)
    data.to_csv(OUT/'B_causal_samples.csv',index=False)
    check('B_complete_source_cohort',len(raw)==7532 and raw.bearing_id.nunique()==6)
    quarantined=pd.read_csv(ROOT/'results/full_ingestion/pronostia_quarantined_records.csv')
    check('B_bad_clock_records_quarantined',len(quarantined)==2 and set(quarantined.source_file)=={'acc_02121.csv','acc_02122.csv'})
    names=['persistence','local_trend','ridge','random_forest'];comparisons=[];predictions=[];events=[];selections=[]
    for fold,roles in enumerate(CARDS[1]['split'],1):
        groups=list(map(set,roles.values()));check('B_disjoint_roles',sum(map(len,groups))==len(set.union(*groups)),fold=fold)
        parts={k:data[data.bearing_id.isin(v)].copy() for k,v in roles.items()}
        fitted={n:fit_b(n,parts['fit']) for n in names}
        tune={n:float(mean_absolute_error(parts['tuning'].target_log_rms,score_b(n,m,parts['tuning']))) for n,m in fitted.items()}
        selected=min(names,key=lambda n:(tune[n],names.index(n)))
        baseline=min(names[:2],key=lambda n:(tune[n],names.index(n)));ml=min(names[2:],key=lambda n:(tune[n],names.index(n)))
        final={n:fit_b(n,pd.concat([parts['fit'],parts['tuning']])) for n in names}
        cal=parts['calibration'];test=parts['test']
        cp=score_b(selected,final[selected],cal)
        residual=np.sort(np.abs(cal.target_log_rms.to_numpy()-cp));k=int(np.ceil((len(residual)+1)*.9));radius=float(residual[min(k,len(residual))-1])
        p=score_b(selected,final[selected],test)
        for name,m in final.items():
            pred=score_b(name,m,test)
            comparisons.append(dict(fold=fold,test_bearing=roles['test'][0],model=name,tuning_mae_log=tune[name],test_n=len(test),
                test_mae_log=float(np.mean(np.abs(test.target_log_rms-pred))),test_rmse_log=float(np.sqrt(np.mean((test.target_log_rms-pred)**2))),
                test_mae_raw=float(np.mean(np.abs(np.expm1(test.target_log_rms)-np.expm1(pred)))),selected=name==selected,
                best_tuning_baseline=name==baseline,best_tuning_ml=name==ml))
        joblib.dump(dict(model=final[selected],selected_model=selected,features=FEATURES_B,radius_log=radius,roles=roles),OUT/f'B_fold{fold}.joblib')
        lookup={};history=[];stream_rows=[];origin_by_time={float(r.elapsed_s):r for r in test.itertuples()}
        source=raw[raw.bearing_id==roles['test'][0]].sort_values('elapsed_s')
        for row in source.to_dict('records'):
            history.append(row);features=prefix_features(history)
            if features is None:continue
            t=float(row['elapsed_s']);x=pd.DataFrame([{**features,'now_log_rms':np.log1p(row['horizontal_centered_rms'])}])
            pred=float(score_b(selected,final[selected],x)[0]);lookup[t]=pred
            events.append(dict(asset_id='PRONOSTIA_'+row['bearing_id'],source_id=row['source_file'],asset_type='laboratory_drive_bearing',
                component='motor',task='future_vibration_indicator',time_basis='test_elapsed_seconds',as_of=t,horizon=300,horizon_unit='seconds',
                estimate_log1p_rms=pred,estimate_rms=float(np.expm1(pred)),lower_log=max(0,pred-radius),upper_log=pred+radius,
                data_quality='valid_observed_vibration_history',model=selected,model_version='motor_execution_v1',review=False,notification=False,fault_probability=None,
                recommendation='Forecast of a future laboratory vibration indicator; compare with later measurements. This is not a remaining-life or EV failure prediction.'))
        replay=np.array([lookup[float(t)] for t in test.elapsed_s]);check('B_batch_equals_prefix_replay',np.allclose(replay,p,atol=1e-9),fold=fold)
        # Re-run a strict prefix independently; changes after the cutoff cannot enter features.
        cut=min(len(source)//2,200);prefix=source.iloc[:cut].to_dict('records')
        pf=prefix_features(prefix);xf=pd.DataFrame([{**pf,'now_log_rms':np.log1p(prefix[-1]['horizontal_centered_rms'])}]);pp=float(score_b(selected,final[selected],xf)[0])
        check('B_prefix_invariance',abs(pp-lookup[float(prefix[-1]['elapsed_s'])])<1e-9,fold=fold)
        check('B_future_target_time',np.allclose(test.target_time_s-test.elapsed_s,300),fold=fold)
        for i,row in enumerate(test.itertuples()):
            pred=float(p[i]);truth=float(row.target_log_rms)
            predictions.append(dict(fold=fold,bearing_id=row.bearing_id,elapsed_s=row.elapsed_s,target_time_s=row.target_time_s,
                true_log_rms=truth,predicted_log_rms=pred,lower_log=max(0,pred-radius),upper_log=pred+radius,
                covers=bool(max(0,pred-radius)<=truth<=pred+radius),interval_width_log=pred+radius-max(0,pred-radius),selected_model=selected))
        selections.append(dict(fold=fold,test_bearing=roles['test'][0],selected_model=selected,best_baseline=baseline,best_ml=ml,radius_log=radius))
        print('B trained',fold,roles['test'][0],selected,flush=True)
    cmp=pd.DataFrame(comparisons);pr=pd.DataFrame(predictions)
    cmp.to_csv(OUT/'B_model_comparison.csv',index=False);pr.to_csv(OUT/'B_heldout_forecasts.csv',index=False);pd.DataFrame(selections).to_csv(OUT/'B_selection.csv',index=False)
    check('B_origins_tested_once',len(pr)==len(data) and not pr.duplicated(['bearing_id','elapsed_s']).any())
    return dict(comparison=cmp.to_dict('records'),forecast_rows=len(pr),events=events,
        mean_bearing_mae_log=float(pr.assign(error=abs(pr.true_log_rms-pr.predicted_log_rms)).groupby('bearing_id').error.mean().mean()),
        mean_bearing_coverage=float(pr.groupby('bearing_id').covers.mean().mean()),mean_interval_width_log=float(pr.interval_width_log.mean()))

def main():
    protocol=dict(task_cards_sha256=hashlib.sha256((ROOT/'results/motor_task_cards.json').read_bytes()).hexdigest(),
        A=dict(candidates=['majority','rms_threshold','logistic C=1','SVM RBF C=1','RF 200 trees leaf3'],selection='tuning macro F1; refit fit+tuning; decision threshold on separate calibration bearings',useful_improvement_absolute_f1=.05),
        B=dict(candidates=['persistence','local_trend_50s','Ridge alpha10','RF 160 trees leaf5'],selection='tuning MAE log indicator; refit fit+tuning; 90% empirical interval on separate bearing',horizon_seconds=300,useful_relative_mae_improvement=.05),
        statement='Configuration and task cards written before running outer test evaluation; all test results reported, no post-test retuning.')
    dump(OUT/'execution_protocol.json',protocol)
    a=monitor_a();b=predict_b()
    events=a.pop('events')+b.pop('events')
    # Normalize both tasks into the same result contract as the battery branch.
    normalized=[]
    for event in events:
        monitoring=event['task']=='bearing_condition_monitoring'
        e=dict(asset_id=event['asset_id'],source_id=event['source_id'],asset_type=event['asset_type'],component='motor',
            task=event['task'],time_basis=event['time_basis'],as_of=event['as_of'],target='documented_bearing_state' if monitoring else 'horizontal_centered_vibration_rms',
            horizon=event['horizon'],horizon_unit=event['horizon_unit'],observed=None,
            estimate=event['estimate'] if monitoring else event['estimate_rms'],unit='state_label' if monitoring else 'source_acceleration_RMS',
            interval=None if monitoring else dict(lower=float(np.expm1(event['lower_log'])),upper=float(np.expm1(event['upper_log'])),interpretation='source-calibrated empirical log interval; no guaranteed coverage'),
            data_quality=event['data_quality'],model=event['model'],model_version=event['model_version'],review=event['review'],notification=event['notification'],recommendation=event['recommendation'],
            evidence_domain='Paderborn laboratory drive-bearing condition' if monitoring else 'PRONOSTIA laboratory future vibration indicator',fault_probability=None)
        normalized.append(e)
    events=normalized
    check('integration_common_contract',all(set(e)==set(events[0]) for e in events))
    check('integration_source_separation',all((e['asset_id'].startswith('PADERBORN_') if e['task']=='bearing_condition_monitoring' else e['asset_id'].startswith('PRONOSTIA_')) for e in events))
    check('integration_no_invented_failure_probabilities',all(e['fault_probability'] is None for e in events))
    (OUT/'motor_events.jsonl').write_text('\n'.join(json.dumps(e,allow_nan=False) for e in events)+'\n')
    pd.DataFrame(CHECKS).to_csv(OUT/'execution_checks.csv',index=False)
    result=dict(status='EXPERIMENTS_EXECUTED_RESEARCH_ONLY',A=a,B=b,checks_passed=len(CHECKS),events=len(events),limits=['External laboratory bearings, not road traction-motor data','Only 12 Paderborn and 6 PRONOSTIA physical bearings','No motor RUL model or vehicle failure probability','Empirical intervals have no coverage guarantee under domain/time shift','Paderborn raw unit fields empty; current/vibration features retained in source numerical scale'])
    dump(OUT/'motor_execution_summary.json',result)
    fig,axs=plt.subplots(3,2,figsize=(11,9))
    p=pd.read_csv(OUT/'B_heldout_forecasts.csv')
    for ax,(bearing,g) in zip(axs.ravel(),p.groupby('bearing_id')):
        ax.plot(g.target_time_s/3600,g.true_log_rms,lw=1,label='Measured log1p RMS');ax.plot(g.target_time_s/3600,g.predicted_log_rms,lw=1,label='300 s forecast')
        ax.set_title(bearing);ax.set_xlabel('Test elapsed hours');ax.set_ylabel('log1p RMS');ax.grid(alpha=.2)
    axs[0,0].legend(fontsize=7);fig.tight_layout();fig.savefig(OUT/'B_forecast_comparison.png',dpi=150);plt.close(fig)
    print(json.dumps(dict(status=result['status'],checks=result['checks_passed'],events=result['events'],B_mean_bearing_mae_log=b['mean_bearing_mae_log']),indent=2),flush=True)
if __name__=='__main__':main()
