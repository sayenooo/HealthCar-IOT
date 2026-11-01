"""Download fixed public NC2023 archives and verify published MD5 before use."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import urllib.request,json,hashlib,sys

ROOT=Path(__file__).resolve().parents[1]

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/fetch_nc_error_analysis_sources.py RAW_DIRECTORY')
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    files=json.loads((ROOT/'data/source_audit/fault_metadata.json').read_text())['files']
    def fetch(f):
        path=out/f['name'];part=path.with_suffix(path.suffix+'.part')
        if not path.exists():
            digest=hashlib.md5();sha=hashlib.sha256();size=0
            with urllib.request.urlopen(f['download_url'],timeout=45) as source,part.open('wb') as dest:
                while block:=source.read(2**20):dest.write(block);digest.update(block);sha.update(block);size+=len(block)
            if size!=f['size'] or digest.hexdigest()!=f['computed_md5']:raise ValueError('Downloaded archive integrity failure '+f['name'])
            part.replace(path)
        digest=hashlib.md5();sha=hashlib.sha256()
        with path.open('rb') as source:
            while block:=source.read(2**20):digest.update(block);sha.update(block)
        if path.stat().st_size!=f['size'] or digest.hexdigest()!=f['computed_md5']:raise ValueError('Existing archive integrity failure '+f['name'])
        result=dict(file=f['name'],bytes=path.stat().st_size,md5=digest.hexdigest(),sha256=sha.hexdigest(),size_and_published_md5_verified=True)
        print(json.dumps(result),flush=True);return result
    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(fetch,f):f for f in files}
        for job in as_completed(jobs):
            try:results.append(job.result())
            except Exception as e:results.append(dict(file=jobs[job]['name'],error=type(e).__name__+': '+str(e)))
            (out/'acquisition.json').write_text(json.dumps(results,indent=2))
    if any('error' in r for r in results):raise SystemExit('Some public downloads failed; inspect acquisition.json. No failed source is accepted.')

if __name__=='__main__':main()
