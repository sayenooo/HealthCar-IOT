"""As-of-start session features; all fault history is added only after reported end."""
from pathlib import Path
from collections import deque,defaultdict
from zipfile import ZipFile
import json,hashlib
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[1];S=R/'data/transactions_source';O=R/'results/session_risk'
C=json.loads((R/'session_risk_protocol.json').read_text())
FLAGS=['is_nonsystem_fault','is_system_issue','is_EV_fault']
def load():
 m=json.loads((S/'source_manifest.json').read_text())
 for item in m['files']:
  p=S/item['name'];assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
 with ZipFile(S/'Dataset.zip') as z:
  for n in z.namelist():assert not Path(n).is_absolute() and '..' not in Path(n).parts
  z.extractall(S/'extracted')
 d=pd.read_csv(S/'extracted/Dataset/Charging_Data.csv',encoding='gb18030');d['row_id']=np.arange(len(d))
 for c in ['Start Time','End Time']:
  d[c]=pd.to_datetime(d[c].str.replace('\\t','',regex=False).str.strip(),errors='coerce')
 d['start']=d['Start Time'];d['end']=d['End Time'];d['technical_code']=d[FLAGS].max(axis=1)
 d['duration_s']=(d.end-d.start).dt.total_seconds()
 d['target30']=((d.technical_code==1)&d.duration_s.gt(0)&d.duration_s.le(1800)).astype(int)
 for c in C['categorical_features']:d[c]=d[c].astype(str).str.replace('\\t','',regex=False).str.strip()
 return d
def main():
 O.mkdir(parents=True,exist_ok=True)
 raw=load();onehot=['is_full_charge','is_user_stop','is_nonsystem_fault','is_system_issue','is_EV_fault','is_other_fault']
 assert raw[onehot].sum(axis=1).eq(1).all()
 assert raw.is_abnormal.eq(raw[['is_nonsystem_fault','is_system_issue','is_EV_fault','is_other_fault']].max(axis=1)).all()
 invalid=raw.start.isna()|raw.end.isna()|raw.duration_s.le(0)
 raw.loc[invalid,['row_id','start','end','duration_s']].to_csv(O/'excluded_invalid_sessions.csv',index=False)
 d=raw.loc[~invalid].sort_values(['start','row_id']).copy();ends=d.sort_values(['end','row_id'])
 endns=ends.end.astype('int64').to_numpy();startns=d.start.astype('int64').to_numpy()
 endpost=ends['Charging Post ID'].to_numpy();tech=ends.technical_code.to_numpy();target=ends.target30.to_numpy()
 hist={w:defaultdict(deque) for w in [7,30]};tot={w:defaultdict(lambda:np.zeros(3,dtype=np.int64)) for w in [7,30]};last={};ptr=0;features=[]
 for row,t in zip(d.itertuples(index=False,name=None),startns):
  # Use indexed Series for field names with spaces, while all time/history loops stay chronological.
  while ptr<len(endns) and endns[ptr]<t:
   post=endpost[ptr];item=(int(endns[ptr]),int(tech[ptr]),int(target[ptr]))
   for w in [7,30]:hist[w][post].append(item);tot[w][post]+=np.array([1,item[1],item[2]])
   last[post]=(item[0],item[1]);ptr+=1
  # Position is fixed by dataframe columns; no current-session outcome is inspected here.
  post=row[d.columns.get_loc('Charging Post ID')];stamp=pd.Timestamp(t);f={}
  for w in [7,30]:
   q=hist[w][post];counts=tot[w][post];cut=t-w*86400*10**9
   while q and q[0][0]<cut:
    item=q.popleft();counts-=np.array([1,item[1],item[2]])
   n,tt,yy=counts
   f['log_completed_'+str(w)+'d']=float(np.log1p(n));f['technical_rate_'+str(w)+'d']=float((tt+1)/(n+10));f['target30_rate_'+str(w)+'d']=float((yy+1)/(n+10))
  prior=last.get(post);f['has_history']=int(prior is not None);f['previous_session_technical']=prior[1] if prior else 0
  f['hours_since_previous_end']=min((t-prior[0])/3.6e12,720.) if prior else 720.
  f['history_max_end_ns']=prior[0] if prior else -1
  hour=stamp.hour+stamp.minute/60+stamp.second/3600
  for name,value,period in [('hour',hour,24),('weekday',stamp.dayofweek,7),('month',stamp.month-1,12)]:f[name+'_sin']=float(np.sin(2*np.pi*value/period));f[name+'_cos']=float(np.cos(2*np.pi*value/period))
  features.append(f)
 x=pd.DataFrame(features,index=d.index);out=pd.concat([d[['row_id','start','end','technical_code','target30','duration_s','end_cause','is_other_fault']+C['categorical_features']],x],axis=1)
 out['label_available']=pd.concat([out.end,out.start+pd.Timedelta(minutes=30)],axis=1).min(axis=1)
 maxend=d.end.max();out['role']='excluded'
 bounds=[('train',pd.Timestamp('2019-12-31'),pd.Timestamp(C['train_end'])),('selection',pd.Timestamp(C['train_end']),pd.Timestamp(C['selection_end'])),('calibration',pd.Timestamp(C['selection_end']),pd.Timestamp(C['calibration_end'])),('test',pd.Timestamp(C['calibration_end']),pd.Timestamp(C['test_end']))]
 for role,lo,hi in bounds:
  mask=out.start.ge(lo)&out.start.lt(hi)&out.label_available.lt(hi)&(out.start+pd.Timedelta(minutes=30)).le(maxend)
  out.loc[mask,'role']=role
 assert (out.history_max_end_ns.lt(out.start.astype('int64'))|out.history_max_end_ns.eq(-1)).all()
 assert np.isfinite(out[C['numeric_features']].to_numpy()).all()
 out.to_parquet(O/'session_features.parquet',index=False)
 summary=dict(raw_rows=len(raw),valid_positive_duration=len(d),excluded_nonpositive_or_invalid=int(invalid.sum()),physical_ev_id_available=False,reported_charging_post_ids=int(d['Charging Post ID'].nunique()),users=int(raw.UserID.nunique()),source_min=str(d.start.min()),source_max_end=str(maxend),technical_coded_total=int(d.technical_code.sum()),technical_within30_total=int(d.target30.sum()),ambiguous_other_fault_total=int(d.is_other_fault.sum()),roles=out.groupby('role').agg(n=('row_id','size'),positive=('target30','sum'),posts=('Charging Post ID','nunique')).to_dict('index'),history='only end < current start; all released valid completed sessions can enter historical context once ended',feature_columns=C['numeric_features']+C['categorical_features'],no_current_session_outcome_features=True,timezone='raw source-local timestamps; timezone unconfirmed')
 (O/'preparation_summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
