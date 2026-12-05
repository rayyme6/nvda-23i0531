"""Exercise real tracking, not a mocked MLflow client, when installed."""
from pathlib import Path
import pytest
from src.data import load_csv
from src.lifecycle import ModelStore, sha256_file
from src.tracking import train_tracked
from scripts.train import lineage_for


def test_real_mlflow_two_snapshots(tmp_path, monkeypatch):
    mlflow = pytest.importorskip('mlflow')
    monkeypatch.delenv('MLFLOW_TRACKING_URI', raising=False)
    root = tmp_path/'lifecycle'
    initial = Path('data/nvda_initial.csv')
    updated = Path('data/nvda.csv')
    first = train_tracked(load_csv(initial), root, lineage_for(initial), 'integration_initial')
    second = train_tracked(load_csv(updated), root, lineage_for(updated), 'integration_update')
    assert first['promoted'] and second['promoted']
    client = mlflow.tracking.MlflowClient(tracking_uri=(root/'mlruns').as_uri())
    assert first['candidate']['mlflow_run_id'] != second['candidate']['mlflow_run_id']
    for result in (first, second):
        info = result['candidate']
        run = client.get_run(info['mlflow_run_id'])
        assert run.info.status == 'FINISHED'
        assert run.data.params['data_sha256'] == info['data_sha256']
        assert run.data.metrics['candidate_brier'] == pytest.approx(info['validation_metrics']['brier'])
        destination = tmp_path/info['model_version']
        destination.mkdir()
        artifact = client.download_artifacts(run.info.run_id, 'model/model.joblib', str(destination))
        assert sha256_file(artifact) == info['model_sha256']
    assert ModelStore(root).active()[1]['model_version'] == second['candidate']['model_version']
