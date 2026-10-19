"""Full fixed-cohort ingestion. Retain feature tables, source hashes and audit metadata.

Paderborn archives are cached outside the deliverable. PRONOSTIA input is an
explicit local Learning_set directory obtained with Git sparse checkout.
"""
from pathlib import Path
import argparse,ctypes,ctypes.util,hashlib,json,re,urllib.request,time
from concurrent.futures import ThreadPoolExecutor,as_completed
import numpy as np,pandas as pd
from scipy.io import loadmat
from scipy.stats import kurtosis
from scipy.signal import welch
import io

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/full_ingestion';OUT.mkdir(exist_ok=True)
COHORT=['K001','K002','K003','K004','K005','K006','KA04','KA15','KA16','KI04','KI14','KI16']
HIGH=['phase_current_1','phase_current_2','vibration_1']
def dump(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def archive_members(path):
    lib=ctypes.CDLL(ctypes.util.find_library('archive'))
    lib.archive_read_new.restype=ctypes.c_void_p
    for name in ['archive_read_support_filter_all','archive_read_support_format_all','archive_read_free']:getattr(lib,name).argtypes=[ctypes.c_void_p]
    lib.archive_read_open_filename.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_size_t]
    lib.archive_read_next_header.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)]
    lib.archive_entry_pathname.argtypes=[ctypes.c_void_p];lib.archive_entry_pathname.restype=ctypes.c_char_p
    lib.archive_entry_size.argtypes=[ctypes.c_void_p];lib.archive_entry_size.restype=ctypes.c_longlong
    lib.archive_read_data.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t];lib.archive_read_data.restype=ctypes.c_longlong
    lib.archive_error_string.argtypes=[ctypes.c_void_p];lib.archive_error_string.restype=ctypes.c_char_p
    a=lib.archive_read_new();lib.archive_read_support_filter_all(a);lib.archive_read_support_format_all(a)
    if lib.archive_read_open_filename(a,str(path).encode(),65536)!=0:raise ValueError('Archive open failed')
    entry=ctypes.c_void_p();buf=ctypes.create_string_buffer(1024*1024)
    try:
        while True:
            code=lib.archive_read_next_header(a,ctypes.byref(entry))
            if code==1:break
            if code!=0:raise ValueError(str(lib.archive_error_string(a)))
            name=lib.archive_entry_pathname(entry).decode();size=lib.archive_entry_size(entry)
            if not name.endswith('.mat'):continue
            chunks=[]
            while True:
                n=lib.archive_read_data(a,buf,len(buf))
                if n<0:raise ValueError(str(lib.archive_error_string(a)))
                if n==0:break
                chunks.append(buf.raw[:n])
            b=b''.join(chunks)
            if len(b)!=size:raise ValueError('Incomplete archive member')
            yield name,b
    finally:lib.archive_read_free(a)

def download_archive(bearing,cache):
    path=cache/(bearing+'.rar');meta=cache/(bearing+'.download.json')
    url='https://groups.uni-paderborn.de/kat/BearingDataCenter/'+bearing+'.rar'
    if path.exists() and meta.exists():
        m=json.loads(meta.read_text())
        if path.stat().st_size==m['total_bytes'] and digest(path)==m['sha256']:return path,m
    # Explicit bounded retries preserve bytes only when the server reports the
    # exact requested range. HTTP response metadata determines completeness.
    offset=path.stat().st_size if path.exists() else 0;total=None
    while total is None or offset<total:
        request=urllib.request.Request(url,headers={'Range':f'bytes={offset}-','Cache-Control':'no-cache'})
        with urllib.request.urlopen(request,timeout=60) as r:
            content_range=r.headers.get('Content-Range')
            if content_range:
                match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',content_range)
                if not match or int(match[1])!=offset:raise ValueError(f'Unexpected range {content_range}')
                total=int(match[3])
            elif offset==0:total=int(r.headers['Content-Length'])
            else:raise ValueError('Server ignored range resume')
            with path.open('ab' if offset else 'wb') as f:
                while True:
                    b=r.read(1024*1024)
                    if not b:break
                    f.write(b);offset+=len(b)
        if offset>total:raise ValueError('Archive exceeds declared length')
    m=dict(bearing_id=bearing,source_url=url,total_bytes=total,sha256=digest(path),download_complete=True)
    dump(meta,m);return path,m

def stats(a,fs):
    centered=a-a.mean();rms=np.sqrt(np.mean(centered*centered));peak=np.max(np.abs(centered))
    if rms<=0:raise ValueError('Zero-variance vibration/current signal')
    f,p=welch(centered,fs=fs,nperseg=min(4096,len(a)))
    energy=np.trapezoid(p,f)
    v=dict(centered_rms=float(rms),kurtosis=float(kurtosis(centered,fisher=False)),crest_factor=float(peak/rms))
    for low,high in [(0,1000),(1000,5000),(5000,min(20000,fs/2))]:
        mask=(f>=low)&(f<high);v[f'band_{low}_{int(high)}_fraction']=float(np.trapezoid(p[mask],f[mask])/energy)
    return v

def process_bearing(bearing,cache):
    csv=OUT/(bearing+'_features.csv');mpath=OUT/(bearing+'_source.json')
    if csv.exists() and mpath.exists():return pd.read_csv(csv),json.loads(mpath.read_text())
    archive,meta=download_archive(bearing,cache);print('Downloaded',bearing,round(meta['total_bytes']/1e6,1),'MB',flush=True)
    rows=[];seen=set();excluded=[];all_members=[]
    for name,b in archive_members(archive):
        stem=Path(name).stem;match=re.fullmatch(r'(N\d+_M\d+_F\d+)_(K[AIB]?\d+)_(\d+)',stem)
        if not match or match[2]!=bearing:raise ValueError('Unexpected source member '+name)
        condition,_,rep=match.groups()
        d=loadmat(io.BytesIO(b),simplify_cells=True);d=next(v for k,v in d.items() if not k.startswith('_'))
        row=dict(bearing_id=bearing,condition_id=condition,replicate=int(rep),source_member=name,
            member_sha256=hashlib.sha256(b).hexdigest(),label=int(not bearing.startswith('K00')),
            nominal_rpm=int(condition.split('_')[0][1:])*100,
            nominal_torque_nm=int(condition.split('_')[1][1:])/10,
            nominal_force_n=int(condition.split('_')[2][1:])*100,
            source_datetime=d['Description']['General']['DateTime'])
        signals={y['Name']:y for y in d['Y']}
        lengths={channel:len(np.asarray(signals[channel]['Data'])) for channel in HIGH}
        all_members.append(dict(source_member=name,member_sha256=hashlib.sha256(b).hexdigest(),samples=lengths))
        if any(n<256000 for n in lengths.values()):
            excluded.append(dict(source_member=name,reason='shorter_than_frozen_256000_sample_window',samples=lengths))
            continue
        for channel in HIGH:
            if channel not in signals:raise ValueError('Required source channel absent')
            y=signals[channel];a=np.asarray(y['Data'],float)
            t=np.asarray(d['X'][int(y['XIndex'])-1]['Data'],float)
            if len(a)!=len(t) or not np.isfinite(a).all() or not (np.diff(t)>0).all():raise ValueError('Signal/time audit failed '+name+' '+channel)
            for key,value in stats(a[:256000],64000).items():row[channel+'_'+key]=value
        assert stem not in seen;seen.add(stem);rows.append(row)
    data=pd.DataFrame(rows).sort_values(['condition_id','replicate']).reset_index(drop=True)
    if len(all_members)!=80 or data.condition_id.nunique()!=4 or len(data)+len(excluded)!=80:raise ValueError('Incomplete four-condition 20-repeat source cohort '+bearing)
    meta.update(source_records=len(all_members),records=len(data),excluded=excluded,all_members=all_members,conditions=sorted(data.condition_id.unique().tolist()),feature_convention='first 256000 points; fs=64000 nominal; shorter records excluded, never padded; no interpolation; raw unit scaling not asserted')
    data.to_csv(csv,index=False);dump(mpath,meta);print('Features complete',bearing,len(data),flush=True)
    return data,meta

def process_pronostia(learning):
    records=[];manifest=[]
    for tree_path in sorted((ROOT/'sources').glob('Bearing*_tree.json')):
        bearing=tree_path.stem[:-5];tree=json.loads(tree_path.read_text())
        items=sorted((x for x in tree['tree'] if x['path'].startswith('acc_') and x['path'].endswith('.csv')),key=lambda x:x['path'])
        for item in items:
            path=learning/bearing/item['path'];b=path.read_bytes()
            blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
            if blob!=item['sha']:raise ValueError('Source Git blob changed '+str(path))
            line=b.decode().splitlines()[0];sep=';' if line.count(';')>line.count(',') else ','
            a=pd.read_csv(io.BytesIO(b),sep=sep,header=None).to_numpy(float)
            if a.shape!=(2560,6) or not np.isfinite(a).all():raise ValueError('Source CSV schema/value mismatch')
            sec=a[0,0]*3600+a[0,1]*60+a[0,2]+a[0,3]/1e6
            row=dict(bearing_id=bearing,record_index=int(item['path'][4:-4]),clock_seconds=float(sec),source_file=item['path'],
                source_blob_sha=blob,condition_id=int(bearing[7]),rpm={1:1800,2:1650,3:1500}[int(bearing[7])],force_n={1:4000,2:4200,3:5000}[int(bearing[7])])
            for c,name in [(4,'horizontal'),(5,'vertical')]:
                for k,v in stats(a[:,c],25600).items():row[name+'_'+k]=v
            records.append(row)
        print('Longitudinal features complete',bearing,len(items),flush=True)
        manifest.append(dict(bearing_id=bearing,records=len(items),all_git_blobs_verified=True,tree_file=str(tree_path.relative_to(ROOT))))
    data=pd.DataFrame(records).sort_values(['bearing_id','record_index']).reset_index(drop=True);quarantine=[]
    for bearing,g in data.groupby('bearing_id'):
        # The full source revealed two erroneous timestamps in Bearing1_1.
        # Preserve original clock values, quarantine mismatches to the documented
        # acquisition schedule, and retain gaps. Never manufacture timestamps.
        elapsed=g.clock_seconds.to_numpy()-float(g.clock_seconds.iloc[0])
        expected=(g.record_index.to_numpy()-int(g.record_index.iloc[0]))*10
        valid=np.abs(elapsed-expected)<.01
        for index in g.index[~valid]:
            row=data.loc[index];quarantine.append(dict(bearing_id=bearing,source_file=row.source_file,record_index=int(row.record_index),clock_seconds=float(row.clock_seconds),reason='timestamp_disagrees_with_documented_cadence_and_neighbors'))
        data.loc[g.index,'elapsed_s']=elapsed
        data.loc[g.index,'valid_source_time']=valid
    assert len(data)==7534 and data.bearing_id.nunique()==6
    data=data[data.valid_source_time].copy()
    for bearing,g in data.groupby('bearing_id'):
        if not (np.diff(g.elapsed_s)>0).all():raise ValueError('Remaining source clock is non-increasing')
    pd.DataFrame(quarantine).to_csv(OUT/'pronostia_quarantined_records.csv',index=False)
    manifest.append(dict(total_source_records=7534,usable_time_records=len(data),quarantined=quarantine))
    data.to_csv(OUT/'pronostia_features.csv',index=False);dump(OUT/'pronostia_full_manifest.json',manifest)
    return data

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--pronostia-learning',type=Path);pa.add_argument('--paderborn-only',action='store_true');a=pa.parse_args()
    cache=ROOT.parent/'tmp/motor_sources/paderborn';cache.mkdir(parents=True,exist_ok=True)
    frames=[];metas=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending={pool.submit(process_bearing,b,cache):b for b in COHORT}
        for future in as_completed(pending):
            frame,meta=future.result();frames.append(frame);metas.append(meta)
    data=pd.concat(frames,ignore_index=True).sort_values(['bearing_id','condition_id','replicate'])
    assert 900<=len(data)<=960 and data.bearing_id.nunique()==12
    data.to_csv(OUT/'paderborn_features.csv',index=False);dump(OUT/'paderborn_full_manifest.json',metas)
    if not a.paderborn_only:
        if a.pronostia_learning is None:pa.error('--pronostia-learning required')
        process_pronostia(a.pronostia_learning)
if __name__=='__main__':main()
