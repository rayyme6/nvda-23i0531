"""Restore exactly the Git-packaged DVC objects without a DVC runtime install."""
import hashlib
import json
from pathlib import Path
from src.data import load_csv, snapshot_sha256


def restore(root=Path('.')):
    root = Path(root)
    manifest = json.loads((root/'evidence/data_manifest.json').read_text())
    for item in manifest['snapshots']:
        target = root/item['path']
        pointer = Path(str(target) + '.dvc')
        digest = item['md5']
        source = root/'dvc-store/files/md5'/digest[:2]/digest[2:]
        data = source.read_bytes()
        if (('md5: '+digest) not in pointer.read_text() or hashlib.md5(data).hexdigest() != digest
                or hashlib.sha256(data).hexdigest() != item['sha256'] or len(data) != item['size']):
            raise ValueError('packaged DVC object integrity failure')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        rows = load_csv(target)
        if len(rows) != item['rows'] or snapshot_sha256(rows) != item['canonical_sha256']:
            raise ValueError('restored data validation failure')
        print(f'{target}: verified {len(rows)} rows')


if __name__ == '__main__':
    restore()
