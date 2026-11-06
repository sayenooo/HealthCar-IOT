"""Recompute snapshot alignment using searchsorted, without pandas merge_asof."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from audit_and_prepare import ROOT,TTL,SIGNALS,read_csv
def main():
 a=pd.read_csv(ROOT/'results/raw_file_audit.csv');g=pd.read_parquet(ROOT/'data/processed/charging_grid_100ms.parquet');checks=[]
 for row in a.itertuples():
  d,_=read_csv(ROOT/row.path);sub=g[g.trial_id==row.trial_id];out=[]
  for key,col in SIGNALS.items():
   if col not in d:assert sub[key].isna().all();continue
   x=d[['Time [s]',col]].dropna().sort_values('Time [s]');bad=x.groupby('Time [s]')[col].nunique();bad=set(bad[bad>1].index)
   x=x.drop_duplicates('Time [s]',keep='last');ts=x.iloc[:,0].to_numpy(float);vs=x.iloc[:,1].to_numpy(float)
   if not len(x):assert sub[key].isna().all();continue
   vs[np.isin(ts,list(bad))]=np.nan
   idx=np.searchsorted(ts,sub.time_s.to_numpy(),side='right')-1
   safe=np.maximum(idx,0);age=sub.time_s.to_numpy()-ts[safe]
   valid=(idx>=0)&(age>=0)&(age<=TTL[key])&np.isfinite(vs[safe]);expected=np.where(valid,vs[safe],np.nan)
   assert np.allclose(expected,sub[key],equal_nan=True,atol=1e-12),row.path+'/'+key
   assert np.allclose(np.where(idx>=0,ts[safe],np.nan),sub[key+'_source_s'],equal_nan=True,atol=1e-12)
   out.append(key)
  assert len(sub)==row.grid_rows
  checks.append(dict(trial_id=row.trial_id,checked_signals=','.join(out),passed=True))
 assert len(a)==g.trial_id.nunique()
 pd.DataFrame(checks).to_csv(ROOT/'results/independent_alignment_checks.csv',index=False)
 r=dict(files_checked=len(a),snapshots_checked=len(g),all_passed=True,method='independent numpy searchsorted comparison of every released-file snapshot',models_or_diagnostic_accuracy_tested=False)
 (ROOT/'results/independent_verification.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
