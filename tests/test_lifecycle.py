import json
from pathlib import Path
import pytest
from sklearn.dummy import DummyClassifier
from src.data import load_csv
from src.features import FEATURES
from src.lifecycle import ModelStore, InsufficientData, evaluate_candidate, gate
from src.model import predict_latest
import src.lifecycle as lifecycle


@pytest.fixture(scope='module')
def snapshots():
    return load_csv('data/nvda_initial.csv'), load_csv('data/nvda.csv')


@pytest.fixture(scope='module')
def candidates(snapshots):
    initial, updated = snapshots
    first, info1 = evaluate_candidate(initial)
    second, info2 = evaluate_candidate(updated, first, info1)
    return (first, info1), (second, info2)


def save(store, pair, version, incumbent=None):
    model, info = pair
    # These are isolated unit tests, not MLflow runs.
    return store.save(model, dict(info, model_version=version, mlflow_run_id='unit-test-only',
                                  incumbent_version=incumbent))


def test_actual_promotion_and_reload(tmp_path, candidates, snapshots):
    store = ModelStore(tmp_path)
    first = save(store, candidates[0], 'nvda-test1')
    assert first['quality_gate']['passed'] and store.apply(first)
    second = save(store, candidates[1], 'nvda-test2', 'nvda-test1')
    assert second['quality_gate']['passed'] and store.apply(second)
    reloaded, actual = ModelStore(tmp_path).active()
    assert actual == second
    assert predict_latest(reloaded, snapshots[1]) == predict_latest(candidates[1][0], snapshots[1])
    assert first['trained_through'] < second['validation_first']
    assert second['trained_through'] < second['validation_first']
    assert first['model_sha256'] != second['model_sha256']


def test_rejected_trained_candidate_retains_incumbent(tmp_path, candidates, snapshots, monkeypatch):
    store = ModelStore(tmp_path)
    first = save(store, candidates[0], 'nvda-test1')
    assert store.apply(first)
    def poor_model(name, rows):
        return DummyClassifier(strategy='constant', constant=0).fit(rows[FEATURES], rows.label.astype(int))
    monkeypatch.setattr(lifecycle, 'fit_model', poor_model)
    bad = evaluate_candidate(snapshots[1], candidates[0][0], candidates[0][1])
    rejected = save(store, bad, 'nvda-rejected', 'nvda-test1')
    assert not rejected['quality_gate']['passed'] and not store.apply(rejected)
    assert store.active()[1] == first
    assert json.loads((tmp_path/'promotions.jsonl').read_text().splitlines()[-1])['action'] == 'REJECT'


def test_corruption_rolls_back(tmp_path, candidates):
    store = ModelStore(tmp_path)
    first = save(store, candidates[0], 'nvda-test1'); assert store.apply(first)
    second = save(store, candidates[1], 'nvda-test2', 'nvda-test1'); assert store.apply(second)
    (tmp_path/second['model_path']).write_bytes(b'corrupted artifact')
    with pytest.raises(ValueError): store.load_version('nvda-test2')
    assert ModelStore(tmp_path).active()[1] == first
    assert json.loads((tmp_path/'promotions.jsonl').read_text().splitlines()[-1])['action'] == 'ROLLBACK'


def test_explicit_rollback(tmp_path, candidates):
    store = ModelStore(tmp_path)
    first = save(store, candidates[0], 'nvda-test1'); assert store.apply(first)
    second = save(store, candidates[1], 'nvda-test2', 'nvda-test1'); assert store.apply(second)
    assert store.rollback() == first and store.active()[1] == first


def test_no_new_matured_data_blocks(snapshots, candidates):
    with pytest.raises(InsufficientData):
        evaluate_candidate(snapshots[0], candidates[0][0], candidates[0][1])
    with pytest.raises(InsufficientData): evaluate_candidate(snapshots[0][:100])


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -.1, 1.1])
def test_bad_metrics_rejected(bad):
    good = dict(n=30, brier=.23, coverage=1., up_fraction=.5)
    assert not gate(dict(good, brier=bad), good, good)['passed']
