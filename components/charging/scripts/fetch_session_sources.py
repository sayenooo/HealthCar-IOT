"""Fetch the pinned Figshare v3 transaction artifacts, not latest mutable files."""
from pathlib import Path
import urllib.request,json,hashlib
R=Path(__file__).resolve().parents[1];S=R/'data/transactions_source'
for item in json.loads((S/'source_manifest.json').read_text())['files']:
 p=S/item['name']
 if not p.exists():
  with urllib.request.urlopen(item['url'],timeout=90) as f:p.write_bytes(f.read())
 assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
 print(item['name'],'SHA256 verified')
