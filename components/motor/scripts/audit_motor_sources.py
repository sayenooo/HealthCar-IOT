"""Audit primary Paderborn MAT samples and mirrored PRONOSTIA CSV snapshots.

This is a source/schema audit, not a trained motor model or completed subplan.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import ctypes,ctypes.util,hashlib,json,urllib.request,io
import numpy as np,pandas as pd
from scipy.io import loadmat
from scipy.stats import kurtosis

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=ROOT/'data/samples';OUT=ROOT/'results';SOURCES=ROOT/'sources'
for p in [SAMPLES,OUT,SOURCES]:p.mkdir(parents=True,exist_ok=True)
API='https://api.github.com/repos/wkzs111/phm-ieee-2012-data-challenge-dataset'
RAW='https://raw.githubusercontent.com/wkzs111/phm-ieee-2012-data-challenge-dataset/master'
def get(url,headers=None,limit=None):
    request=urllib.request.Request(url,headers=headers or {})
    with urllib.request.urlopen(request,timeout=35) as r:return r.read() if limit is None else r.read(limit),{k.lower():v for k,v in r.headers.items()},r.status
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def dump(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')

def extract_one(prefix):
    lib=ctypes.CDLL(ctypes.util.find_library('archive'))
    lib.archive_read_new.restype=ctypes.c_void_p
    for name in ['archive_read_support_filter_all','archive_read_support_format_all','archive_read_free']:
        getattr(lib,name).argtypes=[ctypes.c_void_p]
    lib.archive_read_open_filename.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_size_t]
    lib.archive_read_next_header.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)]
    lib.archive_entry_pathname.argtypes=[ctypes.c_void_p];lib.archive_entry_pathname.restype=ctypes.c_char_p
    lib.archive_entry_size.argtypes=[ctypes.c_void_p];lib.archive_entry_size.restype=ctypes.c_longlong
    lib.archive_read_data.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t];lib.archive_read_data.restype=ctypes.c_longlong
    lib.archive_error_string.argtypes=[ctypes.c_void_p];lib.archive_error_string.restype=ctypes.c_char_p
    handle=lib.archive_read_new();lib.archive_read_support_filter_all(handle);lib.archive_read_support_format_all(handle)
    if lib.archive_read_open_filename(handle,str(prefix).encode(),65536)!=0:raise ValueError('Cannot open archive prefix')
    entry=ctypes.c_void_p()
    try:
        while True:
            code=lib.archive_read_next_header(handle,ctypes.byref(entry))
            if code!=0:raise ValueError('No complete MAT member in downloaded prefix')
            name=lib.archive_entry_pathname(entry).decode();size=lib.archive_entry_size(entry)
            if not name.endswith('.mat'):continue
            chunks=[];buf=ctypes.create_string_buffer(65536)
            while True:
                n=lib.archive_read_data(handle,buf,len(buf))
                if n<0:raise ValueError(str(lib.archive_error_string(handle)))
                if n==0:break
                chunks.append(buf.raw[:n])
            b=b''.join(chunks)
            if len(b)!=size:raise ValueError('Truncated archive member')
            path=SAMPLES/Path(name).name;path.write_bytes(b)
            return path,name
    finally:lib.archive_read_free(handle)

def audit_paderborn(bearing):
    url=f'https://groups.uni-paderborn.de/kat/BearingDataCenter/{bearing}.rar'
    prefix=SAMPLES/f'{bearing}_prefix.rar'
    b,headers,status=get(url,{'Range':'bytes=0-8388607'},8388608)
    assert status==206 and headers.get('content-range','').startswith('bytes 0-'),(status,headers)
    prefix.write_bytes(b);path,member=extract_one(prefix)
    d=loadmat(path,simplify_cells=True);key=next(k for k in d if not k.startswith('_'));d=d[key]
    channels=[]
    for channel in d['Y']:
        values=np.asarray(channel['Data'],float);axis=d['X'][int(channel['XIndex'])-1]
        t=np.asarray(axis['Data'],float);dt=np.diff(t)
        assert len(values)==len(t) and np.isfinite(values).all() and np.isfinite(t).all()
        assert (dt>0).all()
        unit=channel.get('Unit');unit='UNSPECIFIED_IN_MAT' if np.asarray(unit).size==0 else str(unit)
        channels.append(dict(source_id=bearing,file=path.name,channel=channel['Name'],raster=channel['Raster'],
             samples=len(values),time_min=float(t.min()),time_max=float(t.max()),
             observed_rate_hz=float((len(t)-1)/(t[-1]-t[0])),median_dt_s=float(np.median(dt)),
             min_dt_s=float(dt.min()),max_dt_s=float(dt.max()),missing=int(np.isnan(values).sum()),
             duplicate_times=int(len(t)-len(np.unique(t))),unit_field=unit,
             mean=float(values.mean()),minimum=float(values.min()),maximum=float(values.max())))
    manifest=dict(source_id='PADERBORN_'+bearing,source_url=url,source_type='primary_university_archive',
        retrieved_range=headers['content-range'],prefix_sha256=sha(b),archive_member=member,
        member_sha256=sha(path.read_bytes()),member_bytes=path.stat().st_size,
        local_path=str(path.relative_to(ROOT)),entire_archive_downloaded=False,
        state='healthy' if bearing=='K001' else 'outer_ring_fatigue_pitting_after_accelerated_lifetime_test',
        label_source='Lessmeier et al. 2016 Tables 5 and 7',
        nominal_condition_from_filename='1500 rpm; 0.7 Nm; 400 N' if 'N15_M07_F04' in path.name else 'decode filename',
        raw_units_complete=False)
    prefix.unlink()
    return channels,manifest

def inventory_bearing(item):
    name=item['name'];url=API+'/git/trees/'+item['sha']
    data,_,_=get(url);tree=json.loads(data);assert not tree.get('truncated')
    dump(SOURCES/(name+'_tree.json'),tree)
    acc=sorted([x for x in tree['tree'] if x['path'].startswith('acc_') and x['path'].endswith('.csv')],key=lambda x:x['path'])
    temp=[x for x in tree['tree'] if x['path'].startswith('temp_')]
    assert len(acc)>100
    numbers=[int(x['path'][4:-4]) for x in acc]
    assert len(set(numbers))==len(numbers)
    ids=[0,len(acc)//2,len(acc)-1]
    selected=[dict(bearing=name,tree_sha=item['sha'],position=pos,entry=acc[pos]) for pos in ids]
    inventory=dict(bearing_id=name,condition_id=int(name[7]),acc_files=len(acc),temperature_files=len(temp),
        first_acc_file=acc[0]['path'],last_acc_file=acc[-1]['path'],
        sequence_gaps=int(np.sum(np.maximum(np.diff(numbers)-1,0))),
        listed_record_spacing_s=10,nominal_fs_hz=25600,
        rpm={1:1800,2:1650,3:1500}[int(name[7])],radial_force_n={1:4000,2:4200,3:5000}[int(name[7])],
        mirror_tree_sha=item['sha'],scope='full directory inventory; only first/middle/last vibration records downloaded')
    return inventory,selected

def audit_csv(selection):
    bearing=selection['bearing'];entry=selection['entry'];name=entry['path']
    url=RAW+'/Learning_set/'+bearing+'/'+name
    b,_,_=get(url);assert blob(b)==entry['sha'],url+' Git blob identity mismatch'
    path=SAMPLES/bearing/name;path.parent.mkdir(exist_ok=True);path.write_bytes(b)
    first=b.decode().splitlines()[0];sep=';' if first.count(';')>first.count(',') else ','
    a=pd.read_csv(io.BytesIO(b),sep=sep,header=None).to_numpy(float)
    assert a.shape==(2560,6) and np.isfinite(a).all(),(name,a.shape)
    # Columns 1-4 describe recording timestamps; they are not a 25.6 kHz per-sample axis.
    timestamp=a[0,0]*3600+a[0,1]*60+a[0,2]+a[0,3]/1e6
    x=a[:,4];y=a[:,5]
    row=dict(bearing_id=bearing,file=name,record_index=int(name[4:-4]),separator=sep,
        rows=len(a),columns=a.shape[1],nonfinite_values=int((~np.isfinite(a)).sum()),
        recording_start_seconds_of_day=float(timestamp),recorded_vibration_seconds=len(a)/25600,
        horizontal_rms=float(np.sqrt(np.mean(x*x))),vertical_rms=float(np.sqrt(np.mean(y*y))),
        horizontal_peak=float(np.max(np.abs(x))),vertical_peak=float(np.max(np.abs(y))),
        horizontal_kurtosis=float(kurtosis(x,fisher=False)),vertical_kurtosis=float(kurtosis(y,fisher=False)))
    manifest=dict(source_id='PRONOSTIA_'+bearing+'_'+name,source_url=url,source_type='public_mirror_of_FEMTO_ST_measurements',
        git_blob_sha=entry['sha'],mirror_bearing_tree_sha=selection['tree_sha'],sha256=sha(b),bytes=len(b),local_path=str(path.relative_to(ROOT)))
    return row,manifest

def main():
    paderborn=[];manifest=[]
    for bearing in ['K001','KA04']:
        channels,meta=audit_paderborn(bearing);paderborn.extend(channels);manifest.append(meta)
        print('Paderborn sample',meta['archive_member'],'channels',len(channels),flush=True)
    data,_,_=get(API+'/contents/Learning_set');items=json.loads(data)
    assert len(items)==6 and all(x['type']=='dir' for x in items)
    dump(SOURCES/'pronostia_learning_inventory.json',items)
    inventories=[];selections=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for inv,sel in pool.map(inventory_bearing,items):inventories.append(inv);selections.extend(sel)
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row,meta in pool.map(audit_csv,selections):rows.append(row);manifest.append(meta)
    pd.DataFrame(paderborn).to_csv(OUT/'paderborn_channel_audit.csv',index=False)
    pd.DataFrame(inventories).to_csv(OUT/'pronostia_bearing_inventory.csv',index=False)
    samples=pd.DataFrame(rows).sort_values(['bearing_id','record_index'])
    samples.to_csv(OUT/'pronostia_sample_audit.csv',index=False)
    checks=[]
    for bearing,g in samples.groupby('bearing_id'):
        g=g.sort_values('record_index');delta=np.diff(g.recording_start_seconds_of_day)
        # Handle midnight if required. Full time reconstruction remains for ingestion.
        delta=np.where(delta<0,delta+86400,delta)
        expected=np.diff(g.record_index)*10
        error=np.abs(delta-expected)
        checks.append(dict(bearing_id=bearing,snapshots=len(g),timestamp_sequence_agrees_with_10s_cadence=bool(np.all(error<1)),maximum_cadence_discrepancy_seconds=float(error.max())))
    pd.DataFrame(checks).to_csv(OUT/'pronostia_timestamp_checks.csv',index=False)
    dump(OUT/'source_manifest.json',manifest)
    summary=dict(status='DATA_SAMPLE_AUDIT_COMPLETE_MODELS_NOT_STARTED',paderborn_mat_files=2,
        paderborn_channels=len(paderborn),pronostia_learning_bearings=len(inventories),
        pronostia_listed_vibration_files=sum(x['acc_files'] for x in inventories),
        pronostia_downloaded_vibration_files=len(rows),pronostia_verified_rows=sum(x['rows'] for x in rows),
        verified_sample_source_files=len(manifest),timestamp_checks=checks,
        limitations=['Paderborn: two bearing states in sample, not enough for independent model evaluation',
          'Paderborn MAT unit fields empty; raw torque scaling unresolved; nominal condition differs from raw torque mean',
          'Paderborn timestamp jitter observed; nominal sampling and time arrays need an explicit spectral-processing convention',
          'PRONOSTIA: first/middle/last snapshots are schema checks, not a complete degradation trajectory',
          'Original PHM guide gives conflicting temperature frequencies on pages 4 and 6; temperature branch excluded pending verification',
          'Both sources are accelerated laboratory electromechanical-bearing experiments; transfer to EV traction motors not validated'])
    dump(OUT/'audit_summary.json',summary)
    print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
