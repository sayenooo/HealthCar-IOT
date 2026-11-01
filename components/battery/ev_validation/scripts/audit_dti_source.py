"""Public DTI archive preflight; range-read schema only, never score models or unpickle."""
from pathlib import Path
import hashlib,io,json,pickletools,struct,urllib.request,zlib
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/source_audit/dti_20261027'

def request(url,start,end):
    req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}'})
    with urllib.request.urlopen(req,timeout=45) as response:
        if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-'):
            raise ValueError('Expected an exact public HTTP range; full archive not read')
        data=response.read(end-start+2)
        if len(data)!=end-start+1:raise ValueError('Range size mismatch')
        return data

def directory(tail):
    result=[];i=0
    while (i:=tail.find(b'PK\x01\x02',i))>=0:
        f=struct.unpack_from('<4s6H3I5H2I',tail,i);n,e,c=f[10:13]
        name=tail[i+46:i+46+n].decode('utf-8')
        result.append(dict(name=name,compressed_size=f[8],size=f[9],offset=f[-1],method=f[4],crc32=f[7]))
        i+=46+n+e+c
    # Full central directory must be present for an exhaustive directory assertion.
    eocd=tail.rfind(b'PK\x05\x06')
    if eocd<0:raise ValueError('Missing ZIP end record')
    end=struct.unpack_from('<4s4H2IH',tail,eocd)
    if len(result)!=end[4]:raise ValueError('Central directory incomplete')
    return result

def member(url,item,total):
    start=item['offset'];end=min(total-1,start+30+len(item['name'].encode())+item['compressed_size']+1024)
    b=request(url,start,end)
    if b[:4]!=b'PK\x03\x04':raise ValueError('Local header mismatch')
    h=struct.unpack_from('<4s5H3I2H',b);n,e=h[-2:]
    if b[30:30+n].decode()!=item['name'] or h[3]!=item['method']:raise ValueError('Header member mismatch')
    comp=b[30+n+e:30+n+e+item['compressed_size']]
    if item['method']!=8:raise ValueError('Only deflated members supported')
    raw=zlib.decompress(comp,-15)
    if len(raw)!=item['size'] or zlib.crc32(raw)!=item['crc32']:raise ValueError('Member size or CRC mismatch')
    return raw

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'preflight.json').exists():raise RuntimeError('Refusing to overwrite source audit')
    with urllib.request.urlopen('https://zenodo.org/api/records/10656500',timeout=30) as response:meta=json.load(response)
    if meta['metadata']['access_right']!='open':raise ValueError('Source is not public')
    f=next(f for f in meta['files'] if f['key']=='DTI.zip');size=f['size'];url=f['links']['self']
    tail=request(url,size-262144,size-1);items=directory(tail)
    labels=member(url,next(i for i in items if i['name']=='DTI/Labels.xls'),size)
    sample=member(url,next(i for i in items if i['name']=='DTI/0/vin_1.pkl'),size)
    q=pd.read_excel(io.BytesIO(labels));ids={int(x['name'].split('/')[1]) for x in items if x['name'].endswith('/vin_1.pkl')}
    assert list(q.columns)==['Num','Label'] and set(q.Num)==ids and q.Num.nunique()==len(q)
    # Inspect only strings/opcodes; external pickle constructors are never executed.
    strings=[arg for op,arg,_ in pickletools.genops(sample) if op.name in ['SHORT_BINUNICODE','BINUNICODE']]
    audit=dict(source_doi=meta['doi'],public_archive='DTI.zip',archive_bytes=size,central_directory_complete=True,archive_member_count=len(items),vehicles=len(ids),label_counts={str(k):int(v) for k,v in q.Label.value_counts().items()},label_semantics='0/1 observed; engineering definitions and event timing require source confirmation',sample_pickle_strings=strings,signals_inspected=['DTI/0/vin_1.pkl'],signals_scored=[],independent_test_performed=False,full_archive_downloaded=False,full_archive_md5_verified=False,member_crc32_verified=True,blocker='Physical channels, units, scaling and preprocessing provenance for torch serialized tensors do not yet satisfy the frozen 324-feature input contract. Physical identity overlap with NC2023 is undocumented.',restricted_snapshot_source='19006180 current version restricted; excluded. Earlier public-version archive requested before discovery was deleted without unpacking.',checksums={'Labels.xls':hashlib.sha256(labels).hexdigest(),'0_vin_1.pkl':hashlib.sha256(sample).hexdigest()})
    (OUT/'metadata.json').write_text(json.dumps(meta,indent=2));(OUT/'directory.json').write_text(json.dumps(items,indent=2));(OUT/'Labels.xls').write_bytes(labels);(OUT/'0_vin_1.pkl').write_bytes(sample);(OUT/'preflight.json').write_text(json.dumps(audit,indent=2))
    print(json.dumps(audit))

if __name__=='__main__':main()
