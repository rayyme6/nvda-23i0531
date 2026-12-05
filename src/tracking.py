"""Real MLflow run tracking with an export of run metadata for grading."""
import os
from pathlib import Path
from src.lifecycle import ModelStore, atomic_json, evaluate_candidate

EXPERIMENT = 'nvda-market-intelligence'


def train_tracked(bars, root, lineage, trigger):
    from mlflow.tracking import MlflowClient

    store = ModelStore(root)
    old, old_manifest = store.active()
    model, info = evaluate_candidate(bars, old, old_manifest)
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    uri = os.environ.get('MLFLOW_TRACKING_URI') or (root / 'mlruns').as_uri()
    client = MlflowClient(tracking_uri=uri)
    experiment = client.get_experiment_by_name(EXPERIMENT)
    exp_id = experiment.experiment_id if experiment else client.create_experiment(EXPERIMENT)
    run = client.create_run(exp_id, tags={'mlflow.runName': trigger, 'trigger': trigger})
    run_id = run.info.run_id
    version = 'nvda-' + run_id
    try:
        manifest = store.save(model, dict(info, model_version=version, mlflow_run_id=run_id,
                    model_family='forest', lineage=lineage, trigger=trigger,
                    incumbent_version=old_manifest['model_version'] if old_manifest else None))
        for key, value in model.get_params().items():
            client.log_param(run_id, key, str(value))
        for key in ('trained_through','snapshot_through','data_sha256','fitting_data_sha256','training_rows',
                    'validation_first','validation_last_label'):
            client.log_param(run_id, key, str(info[key]))
        for key, value in lineage.items():
            client.log_param(run_id, 'lineage_' + key, str(value))
        for prefix, scores in [('candidate', info['validation_metrics']), ('baseline', info['baseline_metrics']),
                               ('incumbent', info['incumbent_metrics'])]:
            if scores:
                for key, value in scores.items():
                    if value is not None:
                        client.log_metric(run_id, prefix + '_' + key, float(value))
        client.set_tag(run_id, 'quality_gate', 'PASS' if info['quality_gate']['passed'] else 'FAIL')
        directory = store.root / 'models' / version
        client.log_artifact(run_id, str(directory / 'model.joblib'), 'model')
        client.log_artifact(run_id, str(directory / 'manifest.json'), 'model')
        # No promotion unless actual tracking and artifact upload succeeded.
        client.set_terminated(run_id, status='FINISHED')
        promoted = store.apply(manifest)
        client.set_tag(run_id, 'deployment', 'PROMOTED' if promoted else 'REJECTED')
        actual = client.get_run(run_id)
        atomic_json(root / 'run_exports' / (run_id + '.json'),
                    {'run_id': run_id, 'experiment_id': exp_id, 'status': actual.info.status,
                     'params': actual.data.params, 'metrics': actual.data.metrics, 'tags': actual.data.tags,
                     'artifact_paths': ['model/model.joblib','model/manifest.json'],
                     'model_version': version, 'model_sha256': manifest['model_sha256']})
        return {'promoted': promoted, 'candidate': manifest,
                'serving_version': store.active()[1]['model_version'] if store.active()[1] else None}
    except Exception:
        client.set_terminated(run_id, status='FAILED')
        raise
