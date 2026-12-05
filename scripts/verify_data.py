import hashlib
import json
from pathlib import Path
from src.data import load_csv, snapshot_sha256

m = json.loads(Path('evidence/data_manifest.json').read_text())
for s in m['snapshots']:
    p = Path(s['path'])
    rows = load_csv(p)
    assert len(rows) == s['rows']
    assert hashlib.sha256(p.read_bytes()).hexdigest() == s['sha256']
    assert snapshot_sha256(rows) == s['canonical_sha256']
    print(f'{p}: verified {len(rows)} rows and SHA-256')
