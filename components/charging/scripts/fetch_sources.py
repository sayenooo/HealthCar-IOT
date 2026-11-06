"""Fetch pinned public OSF source artifacts and verify published SHA-256."""
from pathlib import Path
import json,hashlib,urllib.request
R=Path(__file__).resolve().parents[1]
for item in json.loads((R/'data/source_manifest.json').read_text()):
 p=R/'data/source'/item['name'];p.parent.mkdir(parents=True,exist_ok=True)
 if not p.exists():
  with urllib.request.urlopen(item['url'],timeout=90) as f:p.write_bytes(f.read())
 assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'],item['name']
 print(item['name'],'verified')
