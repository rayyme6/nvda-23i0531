from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from src.api import create_app
from src.data import load_csv
from src.lifecycle import ModelStore, evaluate_candidate
from src.runtime import Settings


@pytest.fixture(scope='module')
def fitted():
    return evaluate_candidate(load_csv('data/nvda.csv'))


def settings(tmp_path, mode='offline'):
    return Settings('test-roll', mode, Path('data/nvda.csv'), tmp_path)


def test_offline_endpoints(tmp_path, fitted):
    s = settings(tmp_path)
    model, info = fitted
    store = ModelStore(s.model_root)
    manifest = store.save(model, dict(info, model_version='nvda-test', mlflow_run_id='unit-test-only', incumbent_version=None))
    assert store.apply(manifest)
    with TestClient(create_app(s, trainer=lambda *a, **k: None)) as client:
        assert client.get('/health').json() == {'status':'ok','roll_no':'test-roll'}
        assert client.get('/ready').json() == {'ready':True,'model_version':'nvda-test'}
        assert client.get('/prediction/latest').status_code == 404
        p = client.get('/prediction/preview').json()
        assert p['mode'] == 'offline' and 0 <= p['probability_up'] <= 1
        assert p['as_of'] == '2018-02-07'
        assert client.get('/agent/status').json()['state'] == 'OFFLINE_READY'
        m = client.get('/metrics').text
        for name in ('nvda_predictions_total','nvda_data_validation_failures_total','nvda_drift_detected',
                     'nvda_model_retrains_total','nvda_prediction_latency_seconds','nvda_submission_failures_total'):
            assert name in m
        assert 'nvda_predictions_total{status="PREDICTED"} 0.0' in m


def test_unready_when_no_model(tmp_path):
    with TestClient(create_app(settings(tmp_path), trainer=lambda *a, **k: None)) as client:
        assert client.get('/health').status_code == 200
        assert client.get('/ready').status_code == 503
        assert client.get('/prediction/preview').status_code == 503


def test_replay_credentials_required(monkeypatch):
    monkeypatch.setenv('ROLL_NO','test-roll')
    monkeypatch.setenv('DATA_MODE','replay')
    for key in ('MARKET_API_URL','MARKET_API_TOKEN','SESSION_ID'):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ValueError, match='replay requires'):
        Settings.from_env()


def test_offline_without_credentials(monkeypatch):
    monkeypatch.setenv('ROLL_NO','test-roll')
    monkeypatch.setenv('DATA_MODE','offline')
    for key in ('MARKET_API_URL','MARKET_API_TOKEN','SESSION_ID'):
        monkeypatch.delenv(key, raising=False)
    assert Settings.from_env().mode == 'offline'
