"""Fetch source CSVs and verify the byte-level Git blob identities already recorded in HealthCar."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, urllib.request

ROOT=Path(__file__).resolve().parents[1]
BMW={
 'TripA01':('f03f283b51ab4bbdf6980f2d27eebd8251b0ed54',10090),
 'TripA03':('f437ea8302876b75bedabd867892f15a5d779a24',6706),
 'TripA04':('9792bf140ab772686d9e156b3d975ee3b754c623',4124),
 'TripA13':('eb529c1a99f511620c73a59ba91118233bfba7c6',7160),
 'TripA14':('490a642805d4705401c302ce4b74dc072feae00e',6946),
 'TripA17':('87940268b5d8827ca9020e1210e569ea81c7f9b2',6687),
 'TripA18':('4c2d8dd2307bdab591cf14126aa1ff29d1e388d6',8808),
 'TripA24':('fe44129362d10c170a2d8a866263eb77afc0e963',5322)}
def fetch(item):
 name,sha,count=item
 url=('https://raw.githubusercontent.com/HardikJain98/Temperature-Prediction-in-EVs/master/dataset/'+name+'.csv') if name!='CALCE_CS2_cycle_level_dataset' else 'https://raw.githubusercontent.com/RanitDas21/CALCE_CS2_Battery_SOH_ML/main/CALCE_CS2_cycle_level_dataset.csv'
 path=ROOT/'data/raw'/f'{name}.csv'
 if path.exists(): b=path.read_bytes()
 else:
  with urllib.request.urlopen(url,timeout=30) as response:b=response.read()
 actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
 if actual!=sha:raise ValueError(f'{name}: upstream source differs: {actual} != {sha}')
 path.write_bytes(b)
 return dict(source_id=name,url=url,git_blob_sha=actual,sha256=hashlib.sha256(b).hexdigest(),expected_rows=count,bytes=len(b),path=str(path.relative_to(ROOT)),verified=True)
def main():
 (ROOT/'data/raw').mkdir(parents=True,exist_ok=True)
 items=[(name,sha,n) for name,(sha,n) in BMW.items()]+[('CALCE_CS2_cycle_level_dataset','9941f8f388c16e2f67f8c7f0cb9f08ad04ac0dae',5662)]
 with ThreadPoolExecutor(max_workers=4) as pool: result=list(pool.map(fetch,items))
 (ROOT/'data/source_manifest.json').write_text(json.dumps(result,indent=2))
 print(json.dumps([dict(source=x['source_id'],verified=x['verified'],bytes=x['bytes']) for x in result]))
if __name__=='__main__':main()
