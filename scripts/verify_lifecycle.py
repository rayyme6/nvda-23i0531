"""Verify genuine MLflow run records and exact artifact bytes, then reload serving model."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from src.data import load_csv
from src.lifecycle import ModelStore, read_json, sha256_file
from src.model import predict_latest


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', default='evidence/lifecycle')
    p.add_argument('--data', default='data/nvda.csv')
    p.add_argument('--exports-only', action='store_true',
                   help='verify the portable exports and model artifacts without the original MLflow store')
    a = p.parse_args()
    root = Path(a.root).resolve()
    store = ModelStore(root)
    client = None
    if not a.exports_only:
        from mlflow.tracking import MlflowClient
        uri = os.environ.get('MLFLOW_TRACKING_URI') or (root/'mlruns').as_uri()
        client = MlflowClient(tracking_uri=uri)
    exports = sorted((root/'run_exports').glob('*.json'))
    assert len(exports) >= 2, 'expected initial and subsequent runs'
    data_versions = set()
    for file in exports:
        export = read_json(file)
        _, manifest = store.load_version(export['model_version'])
        run_id = export['run_id']
        assert export['status'] == 'FINISHED' and run_id == manifest['mlflow_run_id']
        assert export['model_sha256'] == manifest['model_sha256']
        assert export['params']['data_sha256'] == manifest['data_sha256']
        for metric, value in manifest['validation_metrics'].items():
            if value is not None:
                assert export['metrics']['candidate_' + metric] == value
        if client is not None:
            run = client.get_run(run_id)
            assert run.info.status == export['status'] and run.data.metrics == export['metrics']
            assert run.data.params == export['params'] and run.data.tags == export['tags']
            with TemporaryDirectory() as tmp:
                downloaded = client.download_artifacts(run_id, 'model/model.joblib', tmp)
                assert sha256_file(downloaded) == manifest['model_sha256']
        data_versions.add(manifest['data_sha256'])
        source = 'MLflow run' if client is not None else 'Portable run export'
        print(source, 'verified:', run_id, export['tags'].get('deployment'), manifest['model_sha256'])
    assert len(data_versions) >= 2
    model, manifest = store.active()
    assert manifest is not None and manifest['quality_gate']['passed']
    print('Serving version:', manifest['model_version'], 'trained through:', manifest['trained_through'])
    print('Reloaded prediction:', predict_latest(model, load_csv(a.data)))


if __name__ == '__main__':
    main()
