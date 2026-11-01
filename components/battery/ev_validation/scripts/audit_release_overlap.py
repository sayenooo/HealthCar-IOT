"""Audit source schemas and exact signal reuse; does not score any model."""
from pathlib import Path
import tarfile,io,hashlib,json,sys,time
import numpy as np,pandas as pd
from restricted_source_reader import load

ROOT=Path(__file__).resolve().parents[1]
NEW=Path(sys.argv[1]);OLD=Path(sys.argv[2]);OUT=ROOT/'data/source_audit'
OUT.mkdir(parents=True,exist_ok=True)

def fingerprint(a):
    # Ignore timestamps and source-normalized pack-voltage; retain six source channels.
    return hashlib.sha256(np.ascontiguousarray(a[:,1:7],dtype='<f8').tobytes()).hexdigest()

def main():
    new_hashes={};counts={};labels={};columns=None;bad=[];total=0
    with tarfile.open(NEW,'r|gz') as archive:
        for member in archive:
            if not member.isfile():continue
            raw=archive.extractfile(member).read()
            if 'label/' in member.name and member.name.endswith('.csv'):
                d=pd.read_csv(io.BytesIO(raw));labels.update({int(c):int(y) for c,y in zip(d.car,d.label)})
            elif member.name.endswith('column.pkl'):columns=load(raw)
            elif member.name.endswith('.pkl'):
                a,meta=load(raw);c=int(meta['car']);total+=1
                if a.shape!=(128,8) or not np.isfinite(a).all() or not np.all(np.diff(a[:,-1])>0):bad.append(member.name)
                h=fingerprint(a);new_hashes.setdefault(h,set()).add(c);counts[c]=counts.get(c,0)+1
    overlaps={};old_count=0
    with tarfile.open(OLD,'r|gz') as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith('.pkl') or member.name.endswith('column.pkl'):continue
            a,meta=load(archive.extractfile(member).read());old_count+=1
            h=fingerprint(a)
            if h in new_hashes:
                for c in new_hashes[h]:
                    key=f'{int(meta["car"])}->{c}';overlaps[key]=overlaps.get(key,0)+1
            if old_count%50000==0:print('Overlap audit prior snippets',old_count,flush=True)
    missing=sorted(set(labels)-set(counts))
    result=dict(new_source='NC2023 brand3',new_declared_vehicles=len(labels),new_vehicles_with_data=len(counts),new_snippets=total,new_columns=columns,new_bad_records=len(bad),new_missing_vehicle_ids=missing,new_class_counts=pd.Series([labels[c] for c in counts]).value_counts().to_dict(),old_source='EVBattery dataset3 used previously',old_snippets=old_count,exact_six_channel_overlaps=overlaps,exact_overlap_pairs=len(overlaps),fingerprint='SHA256 of six released float64 sensor channels, excluding timestamp and pack-voltage channel',interpretation='Any match establishes source data reuse for the mapped IDs. No exact match does not prove physical VIN independence; release identities remain anonymized.',new_source_sha256=hashlib.sha256(NEW.read_bytes()).hexdigest(),old_source_sha256=hashlib.sha256(OLD.read_bytes()).hexdigest())
    (OUT/'brand3_overlap_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)

if __name__=='__main__':main()
