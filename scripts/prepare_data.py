"""Build reproducible chronological snapshots from instructor-supplied CSV."""
import argparse
import hashlib
import json
from pathlib import Path
from src.data import load_csv, write_csv, snapshot_sha256


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('--initial-rows', type=int, default=1200)
    p.add_argument('--output', type=Path, default=Path('data'))
    p.add_argument('--manifest', type=Path, default=Path('evidence/data_manifest.json'))
    a = p.parse_args()
    bars = load_csv(a.source)
    if not 0 < a.initial_rows < len(bars):
        p.error('initial rows must be positive and smaller than total rows')
    manifest = {'source_sha256': hashlib.sha256(a.source.read_bytes()).hexdigest(), 'symbol': 'NVDA', 'snapshots': []}
    for name, rows in [('nvda_initial.csv', bars[:a.initial_rows]), ('nvda.csv', bars)]:
        path = a.output / name
        write_csv(path, rows)
        payload = path.read_bytes()
        manifest['snapshots'].append({'path': str(path), 'rows': len(rows), 'first_date': rows[0]['date'], 'last_date': rows[-1]['date'], 'sha256': hashlib.sha256(payload).hexdigest(), 'md5': hashlib.md5(payload).hexdigest(), 'size': len(payload), 'canonical_sha256': snapshot_sha256(rows)})
    a.manifest.parent.mkdir(parents=True, exist_ok=True)
    a.manifest.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, indent=2))

if __name__ == '__main__':
    main()
