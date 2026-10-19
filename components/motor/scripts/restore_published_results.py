"""Restore selected research result tables from compact, SHA256-verified release archives.

Running this script does not train a model or fetch third-party measurement files.
"""
from pathlib import Path
import gzip, json, hashlib

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'PUBLISHED_SOURCE_HASHES.json').read_text(encoding='utf-8'))
for name, expected in manifest.items():
    target = ROOT / name
    source = ROOT / (name + '.gz')
    if not source.is_file():
        raise FileNotFoundError(f'Missing release archive: {source}')
    raw = gzip.decompress(source.read_bytes())
    got = hashlib.sha256(raw).hexdigest()
    if got != expected:
        raise ValueError(f'SHA256 mismatch for {name}: {got} != {expected}')
    if target.exists() and target.read_bytes() != raw:
        raise ValueError(f'Refusing to overwrite a modified result: {target}')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    print(f'RESTORED & VERIFIED {name}')
print(f'All {len(manifest)} published result files restored and checked.')
