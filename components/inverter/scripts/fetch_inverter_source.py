"""Re-fetch the public PHM mirror and verify the exact archives used here."""
from pathlib import Path
import urllib.request,json,hashlib,zipfile,shutil
ROOT=Path(__file__).resolve().parents[1]
def main():
    manifest=json.loads((ROOT/'sources/archive_manifest.json').read_text())
    target=ROOT/'data/raw/NASA_IGBT_Mirror.zip';target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        part=target.with_suffix('.part')
        with urllib.request.urlopen(manifest['source_url'],timeout=90) as src,part.open('wb') as out:shutil.copyfileobj(src,out)
        part.rename(target)
    assert hashlib.sha256(target.read_bytes()).hexdigest()==manifest['sha256'],'Mirror archive differs from the frozen source.'
    with zipfile.ZipFile(target) as z:
        name=next(n for n in z.namelist() if n.endswith('IGBTAgingData_04022009.zip'))
        inner=z.read(name)
    assert hashlib.sha256(inner).hexdigest()=='77cc930c68d7674e694b4aa4f33b94e854bb66b147deb170d0131662f176c2e0'
    (target.parent/'IGBTAgingData_04022009.zip').write_bytes(inner)
    print('Verified both source archives.')
if __name__=='__main__':main()
