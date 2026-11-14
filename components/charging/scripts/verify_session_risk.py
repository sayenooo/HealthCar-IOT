"""Independent history reconstruction, saved-model replay and delayed-report sensitivity."""
from pathlib import Path
import json,hashlib
import pandas as pd,numpy as np,joblib
from threadpoolctl import threadpool_limits
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss,log_loss
from prepare_session_risk import load
from session_risk_reference_gate import verify_recomputation
R=Path(__file__).resolve().parents[1];O=R/'results/session_risk';C=json.loads((R/'session_risk_protocol.json').read_text());CHECKS=[]
def ck(name,v):
 CHECKS.append(dict(check=name,passed=bool(v)))
 if not v:raise AssertionError(name)
def score(b,d):
 if b['selected']=='train_prevalence':p=np.full(len(d),b['train_prevalence'])
 elif b['selected']=='causal_charger_history30':p=d.target30_rate_30d.to_numpy()
 else:
  with threadpool_limits(limits=2):p=b['model'].predict_proba(d[b['features']])[:,1]
 if b['calibrator'] is not None:
  x=np.clip(p,1e-6,1-1e-6);p=b['calibrator'].predict_proba(np.log(x/(1-x)).reshape(-1,1))[:,1]
 return p
def reconstruct(raw,features,delay_minutes=0):
 # Independent prefix-sum method, unlike the preparation program's chronological queues.
 out=features.copy();cols=['log_completed_7d','log_completed_30d','technical_rate_7d','technical_rate_30d','target30_rate_7d','target30_rate_30d','previous_session_technical','hours_since_previous_end','has_history','history_max_end_ns']
 for post,rows in features.groupby('Charging Post ID',sort=False):
  src=raw[raw['Charging Post ID']==post].sort_values(['end','row_id']);end=src.end.astype('int64').to_numpy();start=rows.start.astype('int64').to_numpy()
  tech=src.technical_code.to_numpy();target=src.target30.to_numpy();pt=np.r_[0,np.cumsum(tech)];py=np.r_[0,np.cumsum(target)]
  right=np.searchsorted(end,start-delay_minutes*60*10**9,side='left')
  for w in [7,30]:
   left=np.searchsorted(end,start-w*86400*10**9,side='left');left=np.minimum(left,right);n=right-left
   out.loc[rows.index,'log_completed_'+str(w)+'d']=np.log1p(n)
   out.loc[rows.index,'technical_rate_'+str(w)+'d']=(pt[right]-pt[left]+1)/(n+10)
   out.loc[rows.index,'target30_rate_'+str(w)+'d']=(py[right]-py[left]+1)/(n+10)
  safe=np.maximum(right-1,0);has=right>0
  out.loc[rows.index,'previous_session_technical']=np.where(has,tech[safe],0)
  out.loc[rows.index,'hours_since_previous_end']=np.where(has,np.minimum((start-end[safe])/3.6e12,720),720)
  out.loc[rows.index,'has_history']=has.astype(int)
  out.loc[rows.index,'history_max_end_ns']=np.where(has,end[safe],-1)
 return out,cols
def main():
 raw=load();raw=raw[raw.duration_s>0];d=pd.read_parquet(O/'session_features.parquet');b=joblib.load(O/'session_risk_model.joblib');s=json.loads((O/'summary.json').read_text())
 ck('protocol unchanged after training',hashlib.sha256((R/'session_risk_protocol.json').read_bytes()).hexdigest()==s['protocol_sha256']==b['protocol_sha256'])
 reconstructed,cols=reconstruct(raw,d)
 for col in cols:ck('all historical features independently reconstructed '+col,np.array_equal(d[col],reconstructed[col]) if col=='history_max_end_ns' else np.allclose(d[col],reconstructed[col],atol=1e-12,rtol=0))
 ck('all historical observations strictly before issue',(d.history_max_end_ns<d.start.astype('int64')).all())
 for role,hi in [('train','2021-01-01'),('selection','2021-04-01'),('calibration','2021-07-01'),('test','2022-01-01')]:
  sub=d[d.role==role];ck(role+' labels do not cross boundary',sub.label_available.lt(pd.Timestamp(hi)).all())
 ck('no current-session target columns used',not(set(b['features'])&{'end','duration_s','end_cause','technical_code','target30','is_other_fault','UserID','Temperature(℃)' }))
 ck('target meaning independently checked',d.target30.eq((d.technical_code.eq(1)&d.duration_s.gt(0)&d.duration_s.le(1800)).astype(int)).all())
 test=d[d.role=='test'];p=score(b,test)
 selection=d[d.role=='selection'];all_models=joblib.load(O/'candidate_models.joblib');selection_scores={}
 for name in C['candidates']:
  temp=dict(b,selected=name,model=all_models['models'].get(name),calibrator=None)
  selection_scores[name]=brier_score_loss(selection.target30,score(temp,selection))
 base=min(['train_prevalence','causal_charger_history30'],key=selection_scores.get);best=min(C['candidates'],key=selection_scores.get)
 expected=best if best in ['train_prevalence','causal_charger_history30'] or selection_scores[best]<=.95*selection_scores[base] else base
 ck('independent validation-only method selection',expected==b['selected'])
 ca=d[d.role=='calibration'];cal_p=score(b,ca);ck('calibration alert volume within fixed budget',float((cal_p>=b['threshold']).mean())<=.1000000001)
 saved=pd.read_parquet(O/'test_predictions.parquet');sel=saved[(saved.stage=='calibrated')&saved.selected]
 ck('all saved test scores match model replay',len(sel)==len(test) and np.allclose(p,sel.probability,atol=1e-12))
 for (method,stage),sub in saved.groupby(['method','stage']):
  row=pd.read_csv(O/'test_metrics.csv').query('method == @method and stage == @stage').iloc[0];y=sub.target30.to_numpy();prob=sub.probability.to_numpy()
  ck(method+'/'+stage+' Brier/AP/AUC/logloss recomputed',np.isclose(brier_score_loss(y,prob),row.brier) and np.isclose(average_precision_score(y,prob),row.average_precision) and np.isclose(roc_auc_score(y,prob),row.roc_auc) and np.isclose(log_loss(y,prob),row.logloss))
 idx=np.unique(np.linspace(0,len(test)-1,32).astype(int));single=np.array([score(b,test.iloc[[i]])[0] for i in idx]);ck('32 single-record predictions match batch',np.allclose(single,p[idx],atol=1e-12))
 # Mutating all current-session outcomes must leave inference unchanged.
 altered=test.iloc[idx].copy();altered['target30']=1-altered.target30;altered['duration_s']=999999.;altered['end_cause']='FUTURE_CHANGED'
 ck('future outcome mutation cannot alter issued probability',np.allclose(score(b,altered),p[idx],atol=1e-12))
 # Unknown categorical values are accepted by the trained encoder; no claimed validation on new hardware.
 unknown=test.iloc[[0]].copy();unknown['Charging Post ID']='unseen_test_id';ck('unknown identifier handled',np.isfinite(score(b,unknown)).all())
 def checked_predict(row):
  if any(c not in row for c in b['features']):return None,'insufficient_data'
  if any(not np.isfinite(row[c]) for c in C['numeric_features']):return None,'insufficient_data'
  return float(score(b,pd.DataFrame([row]))[0]),'ok'
 sample=test.iloc[0].to_dict();bad=dict(sample);bad.pop('target30_rate_30d');ck('missing history input rejected',checked_predict(bad)[1]=='insufficient_data')
 bad=dict(sample);bad['technical_rate_7d']=np.nan;ck('nonfinite input rejected',checked_predict(bad)[1]=='insufficient_data')
 # Stress test only: no refit or threshold change after inspecting test performance.
 delayed,_=reconstruct(raw,test,delay_minutes=30);dp=score(b,delayed);y=test.target30.to_numpy();fl=dp>=b['threshold'];tp=int((fl&(y==1)).sum())
 sensitivity=dict(scenario='all previous-session outcomes delayed by 30 minutes beyond reported end',posthoc_sensitivity_only=True,model_and_threshold_frozen=True,n=len(test),average_precision=float(average_precision_score(y,dp)),roc_auc=float(roc_auc_score(y,dp)),brier=float(brier_score_loss(y,dp)),alert_fraction=float(fl.mean()),precision=tp/max(1,int(fl.sum())),recall=tp/max(1,int(y.sum())))
 (O/'delayed_history_sensitivity.json').write_text(json.dumps(sensitivity,indent=2))
 # Export issued risk only; true outcomes remain in the separate evaluation table.
 required=json.loads((R/'reference/healthcar_contract_keys.json').read_text());notices=0
 def generated_events():
  nonlocal notices
  for row,prob in zip(test.itertuples(index=False,name=None),p):
   row=dict(zip(test.columns,row));notify=bool(prob>=b['threshold']);notices+=notify
   item=dict(asset_id='CN_figshare28182251_post_'+str(row['Charging Post ID']),source_id='Figshare28182251v3:row_'+str(row['row_id']),asset_type='reported_charging_post_identifier',component='charging',task='session_technical_termination_risk',time_basis='source_local_timestamp_timezone_unconfirmed',as_of=row['start'].isoformat(),target='reported_technical_fault_coded_session_termination',horizon=30,horizon_unit='minutes',observed=None,estimate=float(prob),unit='probability',interval=None,data_quality='retrospective_asof_history_valid_end_code_latency_assumed',model=b['selected'],model_version='charging-session-risk-v1',review=notify,notification=notify,recommendation='Повышен риск зарегистрированного технического завершения сессии в ближайшие 30 минут. Проверьте статус станции и готовность автомобиля к зарядке; причина сбоя не установлена.' if notify else 'Прогноз риска сохранён; низкая оценка не гарантирует успешную зарядку.',evidence_domain='China_released_completed_sessions_temporal_test_known_charging_posts',fault_probability=float(prob),probability_definition='reported technical session termination within 30 min, not physical component failure',history_latest_end=None if row['history_max_end_ns']==-1 else pd.Timestamp(row['history_max_end_ns']).isoformat())
   assert set(required).issubset(item) and item['observed'] is None
   yield item
 # The archived reference is immutable: recompute independently and compare
 # every event with the strict, SHA-bound source. No overwrite and no rounding
 # of new predictions just to manufacture a matching hash.
 reference_gate=verify_recomputation(
  O/'healthcar_session_risk_results.jsonl',
  R/'reference/runtime_sources.json',
  generated_events(), expected_rows=len(test))
 ck('export warning count matches evaluation',notices==s['alert']['alerts']==reference_gate['notifications'])
 ck('test chronological replay',test.start.is_monotonic_increasing)
 pd.DataFrame(CHECKS).to_csv(O/'verification_checks.csv',index=False)
 out=dict(checks=len(CHECKS),all_passed=True,independent_history_rows=len(d),test_model_replay_rows=len(test),single_record_checks=32,issued_common_results=len(test),notifications=notices,frozen_reference_gate=reference_gate,warning='source end-code timestamp availability is assumed, not independently logged; 30min-delay stress test archived')
 (O/'verification_summary.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));print(json.dumps(sensitivity,indent=2))
if __name__=='__main__':main()
