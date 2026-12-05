"""Verify genuine MLflow run records and exact artifact bytes, then reload serving model."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from mlflow.tracking import MlflowClient
from src.data import load_csv
from src.lifecycle import ModelStore, read_json, sha256_file
from src.model import predict_latest


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', default='evidence/lifecycle')
    p.add_argument('--data', default='data/nvda.csv')
    a = p.parse_args()
    root = Path(a.root).resolve()
    store = ModelStore(root)
    client = MlflowClient(tracking_uri=os.environ.get('MLFLOW_TRACKING_URI') or (root/'mlruns').as_uri())
    exports = sorted((root/'run_exports').glob('*.json'))
    assert len(exports) >= 2, 'expected initial and subsequent runs'
    data_versions = set()
    for file in exports:
        export = read_json(file)
        run = client.get_run(export['run_id'])
        assert run.info.status == 'FINISHED' and run.data.metrics == export['metrics']
        assert run.data.params == export['params']
        _, manifest = store.load_version(export['model_version'])
        with TemporaryDirectory() as tmp:
            downloaded = client.download_artifacts(run.info.run_id, 'model/model.joblib', tmp)
            assert sha256_file(downloaded) == manifest['model_sha256'] == export['model_sha256']
        data_versions.add(run.data.params['data_sha256'])
        print('MLflow run verified:', run.info.run_id, run.data.tags.get('deployment'), manifest['model_sha256'])
    assert len(data_versions) >= 2
    model, manifest = store.active()
    assert manifest is not None and manifest['quality_gate']['passed']
    print('Serving version:', manifest['model_version'], 'trained through:', manifest['trained_through'])
    print('Reloaded prediction:', predict_latest(model, load_csv(a.data)))


if __name__ == '__main__':
    main()
