from pathlib import Path
import json,hashlib,urllib.request
ROOT=Path(__file__).resolve().parents[1]
def main():
 cfg=json.loads((ROOT/'protocol.json').read_text())
 manifest=json.loads((ROOT/'data/source_manifest.json').read_text())
 for m in manifest:
  p=ROOT/m['path']
  if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=m['sha256']:
   p.parent.mkdir(parents=True,exist_ok=True)
   with urllib.request.urlopen(m['url'],timeout=120) as r: p.write_bytes(r.read())
  assert hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'],p
  print('verified',p.name)
if __name__=='__main__':main()
