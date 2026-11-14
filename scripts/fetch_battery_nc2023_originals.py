"""Fetch public original NC2023 Battery archives, preserving frozen identity.

Network is opt-in through this explicit command; files never uploaded.
The pinned v11 source audit is authoritative for size+MD5+Figshare ID.
No changes to the original model training, data or historical evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import urllib.request

PROJECT = Path(__file__).resolve().parents[1]
BATTERY = PROJECT / 'components' / 'battery' / 'ev_validation'
FROZEN = BATTERY / 'protocols' / 'feature_augmentation_v11_freeze.json'
SOURCE = BATTERY / 'data' / 'source_audit' / 'fault_metadata.json'
ALLOWED = {'battery_brand1.tar.gz':41520222,
           'battery_brand2.tar.gz':41519265,
           'battery_brand3.tar.gz':41519169}
CHUNK = 1024*1024

class SourceDownloadError(ValueError):
    pass

def require(condition, message):
    if not condition: raise SourceDownloadError(message)

def hash_file(path):
    md5 = hashlib.md5()
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(CHUNK):
            md5.update(block)
            sha.update(block)
    return md5.hexdigest(),sha.hexdigest()

def pinned_manifest(frozen=FROZEN, source=SOURCE, battery=BATTERY):
    frozen,source,battery=Path(frozen),Path(source),Path(battery)
    protocol=json.loads(frozen.read_text(encoding='utf-8'))
    require(protocol.get('stage')=='DEVELOPMENT_ONLY',
            'the source protocol is not the original development freeze')
    expected=protocol.get('hashes',{}).get('data/source_audit/fault_metadata.json')
    require(isinstance(expected,str) and len(expected)==64
            and hashlib.sha256(source.read_bytes()).hexdigest()==expected,
            'source download manifest diverges from original v11 frozen SHA256')
    manifest=json.loads(source.read_text(encoding='utf-8'))
    require(manifest.get('download_disabled') is False,
            'source publication currently declares downloads disabled')
    records=manifest.get('files')
    require(isinstance(records,list) and len(records)==3,
            'expected exactly the three original source archives')
    result={}
    for record in records:
        name=record.get('name')
        require(isinstance(name,str) and name in ALLOWED
                and name not in result, 'source name missing or unexpected')
        file_id=ALLOWED[name]
        url=record.get('download_url')
        require(url==f'https://ndownloader.figshare.com/files/{file_id}',
                'unexpected source URL / offsite redirect in manifest')
        size=record.get('size')
        digest=record.get('computed_md5')
        require(type(size) is int and size>0 and
                isinstance(digest,str) and re.fullmatch('[0-9a-f]{32}',digest),
                'invalid original archive metadata')
        result[name]={'name':name,'size':size,'md5':digest,'url':url}
    require(set(result)==set(ALLOWED), 'source originals incomplete')
    return [result[name] for name in ALLOWED]

def fetch_to_directory(target, records, *, opener=None):
    """Fetch/RESUME original archives; publish only frozen size+MD5 matches.

    Retry of an interrupted .part requires HTTP 206 and an exact matching
    Content-Range; 200/full-body fallback must not be appended. The complete
    original MD5 is rechecked after every resumed transfer. No existing
    complete original archive is overwritten.
    """
    # An idle connection must not hang a 1.2 GB transfer forever. The
    # partial file remains reusable if a timeout interrupts a read.
    if opener is None:
        opener=lambda request: urllib.request.urlopen(request,timeout=90)
    target=Path(target)
    require(not target.is_symlink(), 'unsafe output directory symlink')
    require(not target.resolve().is_relative_to(PROJECT.resolve()),
            'original archives must not be downloaded into the Git repository')
    require(target.is_dir() or not target.exists(), 'destination not a folder')
    # Validate the *entire* plan before opening any network connection.
    plan=[]
    for record in records:
        name=record['name']
        require(name in ALLOWED and Path(name).name==name,
                'unsafe original archive basename')
        dest=target/name
        part=target/(name+'.part')
        require(not dest.is_symlink() and not part.is_symlink(),
                'symlink to source archive refused')
        require(not (dest.exists() and part.exists()),
                'conflicting complete and partial source paths')
        if dest.exists():
            require(dest.is_file() and dest.stat().st_size==record['size'],
                    'previous archive exists but size does not match')
            md5,sha=hash_file(dest)
            require(md5==record['md5'],
                    'previous archive exists but MD5 does not match')
            plan.append((record,'already_verified',sha))
        elif part.exists():
            require(part.is_file() and part.stat().st_size<=record['size'],
                    'existing partial archive is not a safe regular file')
            plan.append((record,'resume',None))
        else:
            plan.append((record,'download',None))
    target.mkdir(parents=True,exist_ok=True)
    # Refuse an obviously impossible download BEFORE opening any network
    # connection. Keep a 512MiB reserve for filesystem operations. A rerun
    # counts only the remainder of already-verified partial-length bytes.
    remaining=sum(
        record['size'] - ((target/(record['name']+'.part')).stat().st_size
                           if mode=='resume' else 0)
        for record,mode,_ in plan if mode!='already_verified')
    if remaining:
        free=shutil.disk_usage(target).free
        require(free>=remaining+512*1024*1024,
                'insufficient free space for remaining NC2023 bytes plus 512MiB reserve')
    outcomes=[]
    for record,mode,sha_existing in plan:
        name=record['name']
        if mode=='already_verified':
            outcomes.append(dict(name=name,bytes=record['size'],sha256=sha_existing,
                                 status='PRESENT_AND_VERIFIED'))
            continue
        part=target/(name+'.part')
        dest=target/name
        md5,sha=hashlib.md5(),hashlib.sha256()
        existing_size=0
        if mode=='resume':
            with part.open('rb') as initial:
                while block:=initial.read(CHUNK):
                    existing_size+=len(block)
                    md5.update(block);sha.update(block)
            require(existing_size<=record['size'],
                    'partial size changed during verification')
        total=existing_size
        if total<record['size']:
            # Require exact server acknowledgment before writing a single
            # continuation byte to the existing, potentially large .part.
            request=(urllib.request.Request(record['url'],headers={
                    'Range':f'bytes={total}-','Accept-Encoding':'identity'})
                     if total else record['url'])
            with opener(request) as response:
                result_url=(response.geturl() if hasattr(response,'geturl')
                            else record['url'])
                require(result_url.startswith('https://'),
                        'insecure HTTP response for original source file')
                if total:
                    status=(getattr(response,'status',None) or
                            (response.getcode() if hasattr(response,'getcode') else None))
                    headers=getattr(response,'headers',{})
                    content_range=(headers.get('Content-Range') if headers else None)
                    require(status==206 and content_range==
                            f'bytes {total}-{record["size"]-1}/{record["size"]}',
                            'server did not honor exact safe HTTP Range resume')
                # Exclusive create for fresh downloads; append only to a
                # pre-existing partial whose byte prefix was rehashed.
                with part.open('ab' if total else ('xb' if mode=='download' else 'wb')) as output:
                    next_progress=((total//(64*CHUNK))+1)*(64*CHUNK)
                    while block:=response.read(CHUNK):
                        total+=len(block)
                        require(total<=record['size'],
                                'downloaded archive exceeds frozen source size')
                        md5.update(block);sha.update(block)
                        output.write(block)
                        if total>=next_progress:
                            print(f'{name}: {total:,}/{record["size"]:,} bytes downloaded',
                                  flush=True)
                            next_progress+=64*CHUNK
                    output.flush()
                    os.fsync(output.fileno())
        require(total==record['size'] and md5.hexdigest()==record['md5'],
                'downloaded archive size/MD5 mismatch; .part retained')
        require(not dest.exists(), 'original archive appeared during download')
        os.replace(part,dest)
        outcomes.append(dict(name=name,bytes=total,sha256=sha.hexdigest(),
                             status=('RESUMED_AND_VERIFIED' if existing_size else
                                     'DOWNLOADED_AND_VERIFIED')))
    return outcomes

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        records=pinned_manifest()
        result=fetch_to_directory(args.dest,records)
        print(json.dumps({'status':'ORIGINAL_PUBLIC_ARCHIVES_VERIFIED',
                          'research_data_only':True,'battery_ev_validation':False,
                          'archives':result},indent=2))
    except (SourceDownloadError,ValueError,OSError,urllib.error.URLError) as exc:
        # Show the real blocker (size/MD5, Range support, HTTP 403, etc.),
        # never an unsupported model/EV acceptance claim. Limit output size.
        cause=str(exc).replace('\r',' ').replace('\n',' ')[:240]
        print(json.dumps({'status':'BLOCKED','error_type':type(exc).__name__,
                          'reason':cause,
                          'original_archives_verified':False,
                          'external_ev_validation':False},indent=2))
        return 2
    return 0

if __name__=='__main__':
    raise SystemExit(main())
