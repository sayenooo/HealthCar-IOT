"""Optional acquisition of the two source archives used for overlap audit."""
from pathlib import Path
import urllib.request,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
CHOICES={'brand3':('fault_metadata.json',41519169),'prior_evbattery3':('prior_evbattery_metadata.json',41076458)}
def main():
    selected=sys.argv[1:] or ['brand3']
    for key in selected:
        if key not in CHOICES:raise SystemExit('Use brand3 or prior_evbattery3')
        metadata,fileid=CHOICES[key];record=json.loads((ROOT/'data/source_audit'/metadata).read_text());entry=next(f for f in record['files'] if f['id']==fileid)
        out=ROOT/'data/raw'/entry['name'];out.parent.mkdir(parents=True,exist_ok=True)
        if not out.exists():
            part=out.with_suffix(out.suffix+'.part')
            with urllib.request.urlopen(entry['download_url'],timeout=60) as source,part.open('wb') as dest:
                while block:=source.read(2**20):dest.write(block)
            part.rename(out)
        h=hashlib.md5()
        with out.open('rb') as source:
            while block:=source.read(2**20):h.update(block)
        assert out.stat().st_size==entry['size'] and h.hexdigest()==entry['computed_md5'],'Source integrity failed'
        print('Verified',out.name,out.stat().st_size,flush=True)

if __name__=='__main__':main()
