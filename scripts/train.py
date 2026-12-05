"""Train one version or run the initial/update development lifecycle."""
import argparse
import json
from pathlib import Path
from src.data import load_csv
from src.lifecycle import ModelStore, sha256_file
from src.tracking import train_tracked


def lineage_for(path):
    path = Path(path)
    pointer = Path(str(path) + '.dvc')
    import hashlib
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    if not pointer.exists() or ('md5: ' + md5) not in pointer.read_text():
        raise ValueError('missing or mismatched DVC pointer for ' + str(path))
    return {'dataset_path': str(path), 'dvc_md5': md5, 'csv_sha256': sha256_file(path)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', default='data/nvda.csv')
    p.add_argument('--root', default='evidence/lifecycle')
    p.add_argument('--demo', action='store_true')
    args = p.parse_args()
    store = ModelStore(args.root)
    if args.demo:
        if store.pointer.exists():
            p.error('demo requires a fresh lifecycle directory; use --root for another run')
        paths = ['data/nvda_initial.csv', 'data/nvda.csv']
    else:
        paths = [args.data]
    for path in paths:
        outcome = train_tracked(load_csv(path), args.root, lineage_for(path),
                                'initial_training' if not store.pointer.exists() else 'changed_snapshot')
        print(json.dumps(outcome, indent=2, allow_nan=False))
        if store.active()[1] is None:
            raise RuntimeError('bootstrap model rejected; no serving artifact')


if __name__ == '__main__':
    main()
