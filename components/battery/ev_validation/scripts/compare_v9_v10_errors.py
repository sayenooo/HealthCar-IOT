"""Descriptive paired audit only: never a fitted ensemble or new validation."""
from pathlib import Path
import json,hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
a_path=ROOT/'reports/experiments/20261029_profile_v9_operating_point/outer_predictions.csv'
b_path=ROOT/'reports/experiments/20261104_conditional_v10/predictions.csv'
out=ROOT/'reports/experiments/20261104_v9_v10_paired_audit';out.mkdir(exist_ok=True)
a=pd.read_csv(a_path);b=pd.read_csv(b_path);b=b[b.variant=='ridge_full_q90']
m=a.merge(b,on=['source','fold','car','label'],suffixes=('_v9','_v10'),validate='one_to_one');assert len(m)==347
m['transition']=m.predicted_anomaly_v9.astype(str)+'->'+m.predicted_anomaly_v10.astype(str)
rows=[]
for source,g in m.groupby('source'):
 p=g[g.label==1];n=g[g.label==0]
 groups={}
 for name,old,new in [('both_detected',1,1),('lost',1,0),('gained',0,1),('both_missed',0,0)]:groups[name]=sorted(map(int,p.loc[(p.predicted_anomaly_v9==old)&(p.predicted_anomaly_v10==new),'car']))
 assert sum(map(len,groups.values()))==len(p)
 union=(g.predicted_anomaly_v9|g.predicted_anomaly_v10).astype(bool)
 tp=int((union&(g.label==1)).sum());fp=int((union&(g.label==0)).sum())
 rows.append(dict(source=source,**groups,union_TP=tp,union_FP=fp,union_recall=tp/len(p),union_fpr=fp/len(n),union_is_posthoc_diagnostic_only=True))
m[['source','fold','car','label','predicted_anomaly_v9','predicted_anomaly_v10','transition','score_v9','score_v10']].to_csv(out/'paired_predictions.csv',index=False)
result={'scope':'Posthoc disclosed-development audit; no retraining, accepted ensemble or independent test','sources':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [a_path,b_path]},'results':rows}
(out/'summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(rows,indent=2))
