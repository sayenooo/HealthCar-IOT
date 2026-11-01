"""Source-only audit and frozen whole-vehicle roles; no model scoring."""
from pathlib import Path
import sys, tarfile, io, json, hashlib, heapq
import numpy as np,pandas as pd
from sklearn.model_selection import train_test_split
from restricted_source_reader import load

ROOT=Path(__file__).resolve().parents[1]
SENSORS=['volt','current','soc','max_single_volt','min_single_volt','max_temp','min_temp']
def snippet_features(a):
    x=np.column_stack([a[:,:7],a[:,3]-a[:,4],a[:,5]-a[:,6]])
    q=np.quantile(x,[.25,.5,.75],axis=0);dx=np.diff(x,axis=0)
    return np.stack([x.mean(0),x.std(0),x.min(0),x.max(0),q[0],q[1],q[2],x[0],x[-1],x[-1]-x[0],np.abs(dx).mean(0),dx.std(0)],axis=1).ravel()
def aggregate(v):
    a=np.asarray(v);return np.r_[np.median(a,0),np.quantile(a,.75,axis=0)-np.quantile(a,.25,axis=0),np.quantile(a,.9,axis=0)]
def main():
    raw=Path(sys.argv[1]);audit=ROOT/'data/source_audit';out=ROOT/'data/processed'
    if (audit/'external_preparation.json').exists():raise RuntimeError('Already prepared; preserve prior source audit')
    overlap=json.loads((audit/'brand3_overlap_audit.json').read_text())
    excluded={int(k.split('->')[1]) for k in overlap['exact_six_channel_overlaps']}
    labels={};cols=None
    with tarfile.open(raw,'r|gz') as t:
        for m in t:
            if not m.isfile():continue
            if 'label/' in m.name and m.name.endswith('.csv'):
                d=pd.read_csv(io.BytesIO(t.extractfile(m).read()));labels.update({int(c):int(y) for c,y in zip(d.car,d.label)})
            elif m.name.endswith('column.pkl'):cols=load(t.extractfile(m).read())
    assert cols==SENSORS+['timestamp']
    reservoirs={c:[] for c in labels};counts={c:0 for c in labels};hashcars={};total=0
    with tarfile.open(raw,'r|gz') as t:
        for m in t:
            if not m.isfile() or not m.name.endswith('.pkl') or m.name.endswith('column.pkl'):continue
            a,meta=load(t.extractfile(m).read());c=int(meta['car']);total+=1
            assert a.shape==(128,8) and np.isfinite(a).all() and np.all(np.diff(a[:,-1])>0)
            assert c in labels and (str(meta['label'])!='00')==bool(labels[c])
            counts[c]+=1;h=hashlib.sha256(np.ascontiguousarray(a[:,:7],dtype='<f8').tobytes()).hexdigest()
            hashcars.setdefault(h,set()).add(c)
            rank=int(hashlib.sha256(m.name.encode()).hexdigest(),16);heap=reservoirs[c]
            if len(heap)<256 or rank < -heap[0][0]:
                row=(-rank,m.name,snippet_features(a),h)
                if len(heap)<256:heapq.heappush(heap,row)
                else:heapq.heapreplace(heap,row)
    crosshashes={h for h,cs in hashcars.items() if len(cs)>1}
    names=json.loads((out/'vehicle_feature_names.json').read_text());rows=[];selected=[]
    for c,heap in sorted(reservoirs.items()):
        if c in excluded:continue
        keep=[r for r in heap if r[3] not in crosshashes]
        if not keep:continue
        rows.append(dict(car=c,label=labels[c],snippets_sampled=len(keep),**dict(zip(names,aggregate([r[2] for r in keep])))))
        selected.extend(dict(car=c,member=r[1],signal_sha256_no_timestamp=r[3]) for r in keep)
    df=pd.DataFrame(rows);df.to_csv(out/'brand3_vehicle_features.csv',index=False)
    pd.DataFrame(selected).to_csv(audit/'brand3_selected_snippets.csv',index=False)
    assert df.label.value_counts().min()>=5 and len(df)>=25
    ci,ti=train_test_split(np.arange(len(df)),test_size=.65,stratify=df.label,random_state=20261022)
    roles=pd.DataFrame([dict(car=int(df.iloc[i].car),label=int(df.iloc[i].label),role=role) for role,ix in [('calibration',ci),('external_test',ti)] for i in ix])
    roles.to_csv(ROOT/'data/splits/brand3_external_roles.csv',index=False)
    summary=dict(source='NC2023 brand3',source_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),declared_vehicles=len(labels),data_vehicles=len(df),snippets_audited=total,class_counts=df.label.value_counts().to_dict(),missing_vehicle_ids=[c for c in labels if counts[c]==0],excluded_prior_overlap_ids=sorted(excluded),excluded_cross_vehicle_duplicate_hashes=len(crosshashes),roles=roles.groupby(['role','label']).size().to_dict().__str__(),feature_sha256=hashlib.sha256((out/'brand3_vehicle_features.csv').read_bytes()).hexdigest(),role_sha256=hashlib.sha256((ROOT/'data/splits/brand3_external_roles.csv').read_bytes()).hexdigest(),prior_source_overlap_audit_complete=True,physical_vin_cross_release_mapping_verified=False,independence='External source-group benchmark only. Cross-release physical VIN mapping is not supplied; zero exact signal matches cannot establish universal physical independence.',model_scores_seen=False)
    (audit/'external_preparation.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':main()
