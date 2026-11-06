"""Temporal prediction of reported technical termination within 30 minutes."""
from pathlib import Path
import json,hashlib,warnings
import pandas as pd,numpy as np,joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder,OrdinalEncoder,StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss,log_loss,precision_recall_fscore_support
from threadpoolctl import threadpool_limits
R=Path(__file__).resolve().parents[1];O=R/'results/session_risk';C=json.loads((R/'session_risk_protocol.json').read_text());NUM=C['numeric_features'];CAT=C['categorical_features'];FEATURES=NUM+CAT
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False,default=str))
def logit(p):p=np.clip(np.asarray(p),1e-6,1-1e-6);return np.log(p/(1-p)).reshape(-1,1)
def apply_cal(p,model):return model.predict_proba(logit(p))[:,1] if model is not None else np.asarray(p)
def metrics(y,p):
 y=np.asarray(y);p=np.asarray(p);ece=0.
 bins=np.minimum((p*10).astype(int),9)
 for b in range(10):
  mask=bins==b
  if mask.any():ece+=mask.mean()*abs(y[mask].mean()-p[mask].mean())
 return dict(n=len(y),positives=int(y.sum()),prevalence=float(y.mean()),average_precision=float(average_precision_score(y,p)),roc_auc=float(roc_auc_score(y,p)),brier=float(brier_score_loss(y,p)),logloss=float(log_loss(y,np.clip(p,1e-12,1-1e-12),labels=[0,1])),ece10=float(ece))
def main():
 data=pd.read_parquet(O/'session_features.parquet');tr=data[data.role=='train'];va=data[data.role=='selection'];ca=data[data.role=='calibration'];te=data[data.role=='test']
 assert max(tr.label_available)<min(va.start) and max(va.label_available)<min(ca.start) and max(ca.label_available)<min(te.start)
 forbidden=['end','duration_s','end_cause','technical_code','target30','is_other_fault']
 assert not set(forbidden)&set(FEATURES)
 pre=ColumnTransformer([('num',StandardScaler(),NUM),('cat',OneHotEncoder(handle_unknown='ignore'),CAT)])
 pre_tree=ColumnTransformer([('num','passthrough',NUM),('cat',OrdinalEncoder(handle_unknown='use_encoded_value',unknown_value=-1),CAT)],sparse_threshold=0)
 logistic=make_pipeline(pre,LogisticRegression(C=1.,max_iter=400))
 hgb=make_pipeline(pre_tree,HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,min_samples_leaf=100,learning_rate=.08,l2_regularization=10,early_stopping=False,random_state=2026,categorical_features=list(range(len(NUM),len(FEATURES)))))
 learned={};warn=[]
 with threadpool_limits(limits=2):
  for name,model in [('logistic',logistic),('hist_gradient_boosting',hgb)]:
   with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter('always');model.fit(tr[FEATURES],tr.target30)
   warn.extend(dict(model=name,message=str(w.message)) for w in caught);learned[name]=model;print('fit',name,flush=True)
  prevalence=float(tr.target30.mean())
  raw={}
  for role,d in [('selection',va),('calibration',ca),('test',te)]:
   raw[role]={'train_prevalence':np.full(len(d),prevalence),'causal_charger_history30':d.target30_rate_30d.to_numpy()}
   raw[role].update({name:model.predict_proba(d[FEATURES])[:,1] for name,model in learned.items()})
 scores={name:metrics(va.target30,p)['brier'] for name,p in raw['selection'].items()}
 baseline=min(['train_prevalence','causal_charger_history30'],key=scores.get);best=min(C['candidates'],key=scores.get)
 selected=best if best in ['train_prevalence','causal_charger_history30'] or scores[best]<=.95*scores[baseline] else baseline
 calibrators={};calibration_decisions=[];test_preds=[];cal_preds={};rows=[]
 midpoint=ca.start.iloc[len(ca)//2];first=(ca.start<midpoint)&(ca.label_available<midpoint);second=ca.start.ge(midpoint)
 for name in C['candidates']:
  early=LogisticRegression(C=1.,max_iter=400).fit(logit(raw['calibration'][name][first]),ca.target30.to_numpy()[first])
  candidate=apply_cal(raw['calibration'][name][second],early);original=raw['calibration'][name][second]
  accept=brier_score_loss(ca.target30.to_numpy()[second],candidate)<brier_score_loss(ca.target30.to_numpy()[second],original)
  final=LogisticRegression(C=1.,max_iter=400).fit(logit(raw['calibration'][name]),ca.target30) if accept else None
  calibrators[name]=final;cal_preds[name]=apply_cal(raw['calibration'][name],final)
  calibration_decisions.append(dict(method=name,accepted=bool(accept),early_n=int(first.sum()),later_n=int(second.sum()),later_raw_brier=float(brier_score_loss(ca.target30.to_numpy()[second],original)),later_platt_brier=float(brier_score_loss(ca.target30.to_numpy()[second],candidate))))
  for kind,pred in [('raw',raw['test'][name]),('calibrated',apply_cal(raw['test'][name],final))]:
   met=metrics(te.target30,pred);rows.append(dict(method=name,stage=kind,selected=name==selected,**met))
   z=te[['row_id','start','end','target30','technical_code','end_cause','duration_s','Charging Post ID','Location Information','District Name']].copy();z['method']=name;z['stage']=kind;z['probability']=pred;z['selected']=name==selected;test_preds.append(z)
 # Select one alert threshold on calibration; test labels never influence selection or calibration.
 cp=cal_preds[selected];options=[]
 for q in np.linspace(.9,1.,101):
  threshold=float(np.nextafter(np.quantile(cp,q),np.inf));flag=cp>=threshold
  if flag.mean()>.1000000001:continue
  tp=int((flag&(ca.target30.to_numpy()==1)).sum());precision=tp/max(1,int(flag.sum()));recall=tp/max(1,int(ca.target30.sum()));f1=2*precision*recall/max(1e-15,precision+recall)
  options.append(dict(threshold=threshold,alert_fraction=float(flag.mean()),precision=precision,recall=recall,f1=f1))
 options.append(dict(threshold=1.000001,alert_fraction=0.,precision=0.,recall=0.,f1=0.))
 policy=max(options,key=lambda x:(x['f1'],-x['alert_fraction'],-x['threshold']))
 predictions=pd.concat(test_preds,ignore_index=True);predictions.to_parquet(O/'test_predictions.parquet',index=False);pd.DataFrame(rows).to_csv(O/'test_metrics.csv',index=False)
 pd.DataFrame([dict(method=n,brier=b,selected=n==selected) for n,b in scores.items()]).to_csv(O/'selection_comparison.csv',index=False)
 dump(O/'calibration_decisions.json',calibration_decisions);dump(O/'training_warnings.json',warn)
 finaltest=apply_cal(raw['test'][selected],calibrators[selected]);flag=finaltest>=policy['threshold'];y=te.target30.to_numpy();tp=int((flag&(y==1)).sum());fp=int((flag&(y==0)).sum());fn=int((~flag&(y==1)).sum())
 lead=te.loc[flag&(y==1),'duration_s']/60
 chosen=next(row for row in rows if row['method']==selected and row['stage']=='calibrated')
 baseline_rows=[row for row in rows if row['method'] in ['train_prevalence','causal_charger_history30'] and row['stage']=='calibrated'];bestbase=min(baseline_rows,key=lambda row:row['brier'])
 # This minimum is a descriptive comparison of predeclared baselines, never used to replace the selected pipeline.
 out=dict(selected=selected,selection_scores=scores,selection_reference_baseline=baseline,calibration_policy=policy,test=chosen,test_best_prespecified_baseline=bestbase,relative_brier_improvement_vs_best_baseline=float(1-chosen['brier']/bestbase['brier']),alert=dict(threshold=policy['threshold'],alerts=int(flag.sum()),alert_fraction=float(flag.mean()),tp=tp,fp=fp,fn=fn,precision=tp/max(1,int(flag.sum())),recall=tp/max(1,int(y.sum())),lead_time_minutes_median=float(lead.median()) if len(lead) else None,lead_time_minutes_q25=float(lead.quantile(.25)) if len(lead) else None,lead_time_minutes_q75=float(lead.quantile(.75)) if len(lead) else None),test_posts_seen_in_train=int(te['Charging Post ID'].isin(tr['Charging Post ID']).sum()),test_posts_unseen_rows=int((~te['Charging Post ID'].isin(tr['Charging Post ID'])).sum()),protocol_sha256=hashlib.sha256((R/'session_risk_protocol.json').read_bytes()).hexdigest(),source='reported end-cause labels; not independent physical fault verification')
 dump(O/'summary.json',out)
 bundle=dict(selected=selected,model=learned.get(selected),calibrator=calibrators[selected],train_prevalence=prevalence,threshold=policy['threshold'],features=FEATURES,numeric=NUM,categorical=CAT,protocol_sha256=out['protocol_sha256'])
 joblib.dump(bundle,O/'session_risk_model.joblib')
 # Save all candidate estimators to permit independent calibration/selection checks.
 joblib.dump(dict(models=learned,calibrators=calibrators,train_prevalence=prevalence),O/'candidate_models.joblib')
 print(json.dumps(out,indent=2))
if __name__=='__main__':main()
