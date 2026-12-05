"""Chronological quality gate and durable, hash-verified serving artifacts."""
import hashlib
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import joblib
import sklearn
from src.data import snapshot_sha256
from src.features import FEATURES
from src.drift import reference_profile
from src.model import fit_model, metrics, probabilities, training_rows

MODEL_FAMILY = 'forest'
POLICY = {'bootstrap_window': 60, 'update_window': 30, 'min_train': 200,
          'min_each_class': 5, 'baseline_brier_margin': .02,
          'incumbent_brier_margin': 0.0}


class InsufficientData(ValueError):
    pass


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def atomic_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.tmp-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, indent=2, allow_nan=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def gate(candidate, baseline, incumbent=None):
    """Fail closed; require support, finite metrics, coverage and no degradation."""
    reasons = []
    for name, score in [('candidate', candidate), ('baseline', baseline)] + (
            [('incumbent', incumbent)] if incumbent is not None else []):
        n, brier, coverage, up = (score.get(k) for k in ('n','brier','coverage','up_fraction'))
        if (not isinstance(n, int) or n < POLICY['update_window'] or
                not isinstance(brier, (float, int)) or not math.isfinite(brier) or not 0 <= brier <= 1 or
                coverage != 1.0 or not isinstance(up, (float,int)) or not math.isfinite(up) or
                not 0 <= up <= 1 or min(n*up, n*(1-up)) < POLICY['min_each_class'] - 1e-8):
            reasons.append(f'{name}_invalid_metrics_or_support')
    if not reasons:
        if candidate['brier'] > baseline['brier'] + POLICY['baseline_brier_margin']:
            reasons.append('baseline_quality')
        if incumbent is not None:
            if candidate['n'] != incumbent['n']:
                reasons.append('different_validation_support')
            if candidate['brier'] > incumbent['brier'] + POLICY['incumbent_brier_margin']:
                reasons.append('incumbent_quality')
        if candidate['n'] != baseline['n']:
            reasons.append('different_baseline_support')
    return {'passed': not reasons, 'reasons': reasons, 'criteria': dict(POLICY)}


def evaluate_candidate(bars, incumbent=None, incumbent_manifest=None):
    rows = training_rows(bars)
    if (incumbent is None) != (incumbent_manifest is None):
        raise ValueError('incumbent and manifest must be supplied together')
    n = POLICY['bootstrap_window'] if incumbent is None else POLICY['update_window']
    if len(rows) < POLICY['min_train'] + n + 1:
        raise InsufficientData('not enough matured rows')
    val = rows.iloc[-n:]
    train = rows[rows.label_date < val.index[0]]
    if len(train) < POLICY['min_train'] or train.label.nunique() != 2:
        raise InsufficientData('not enough training support')
    if min(val.label.value_counts().reindex([0,1], fill_value=0)) < POLICY['min_each_class']:
        raise InsufficientData('not enough validation class support')
    if incumbent_manifest is not None:
        if val.index[0] <= incumbent_manifest['trained_through']:
            raise InsufficientData('validation overlaps incumbent fitting cutoff')
        if rows.label_date.max() <= incumbent_manifest['snapshot_through']:
            raise InsufficientData('no newly matured observation since incumbent snapshot')
    model = fit_model(MODEL_FAMILY, train)
    candidate = metrics(val, probabilities(model, val))
    baseline = metrics(val, val.up60)
    old = metrics(val, probabilities(incumbent, val)) if incumbent is not None else None
    decision = gate(candidate, baseline, old)
    cutoff = str(train.label_date.max())
    fitting_bars = [b for b in bars if b['date'] <= cutoff]
    info = {'trained_through': cutoff, 'snapshot_through': str(bars[-1]['date']),
            'data_sha256': snapshot_sha256(bars), 'fitting_data_sha256': snapshot_sha256(fitting_bars),
            'training_rows': len(train), 'drift_reference': reference_profile(train), 'validation_first': str(val.index[0]),
            'validation_last_label': str(val.label_date.max()),
            'validation_metrics': candidate, 'baseline_metrics': baseline,
            'incumbent_metrics': old, 'quality_gate': decision}
    return model, info


class ModelStore:
    """Single-writer lifecycle; readers see an atomic pointer to immutable versions."""
    def __init__(self, root):
        self.root = Path(root)
        self.pointer = self.root / 'model_manifest.json'

    def _version_dir(self, version):
        if not isinstance(version, str) or not version.startswith('nvda-') or not version[5:].isalnum():
            raise ValueError('invalid version')
        return self.root / 'models' / version

    def save(self, model, manifest):
        version = manifest['model_version']
        directory = self._version_dir(version)
        directory.mkdir(parents=True, exist_ok=False)
        artifact = directory / 'model.joblib'
        joblib.dump(model, artifact, compress=3)
        result = dict(manifest, model_path=str(artifact.relative_to(self.root)),
                      model_sha256=sha256_file(artifact), sklearn_version=sklearn.__version__,
                      features=list(FEATURES))
        atomic_json(directory / 'manifest.json', result)
        return result

    def load_version(self, version):
        directory = self._version_dir(version)
        manifest = read_json(directory / 'manifest.json')
        path = directory / 'model.joblib'
        if (manifest['model_version'] != version or manifest['model_path'] != str(path.relative_to(self.root))
                or manifest['model_sha256'] != sha256_file(path)):
            raise ValueError('model artifact hash or identity mismatch')
        if manifest['features'] != FEATURES or manifest['sklearn_version'] != sklearn.__version__:
            raise ValueError('model environment or feature mismatch')
        # Only deserialize locally produced, hash-verified trusted artifacts.
        return joblib.load(path), manifest

    def active(self):
        if not self.pointer.exists():
            return None, None
        pointer = read_json(self.pointer)
        try:
            model, manifest = self.load_version(pointer['model_version'])
            if pointer['model_sha256'] != manifest['model_sha256']:
                raise ValueError('active pointer hash mismatch')
            return model, manifest
        except Exception:
            previous = pointer.get('previous_model_version')
            if not previous:
                raise
            model, manifest = self.load_version(previous)
            self._activate(manifest, None)
            self.record('ROLLBACK', manifest, pointer['model_version'], 'artifact_load_failure')
            return model, manifest

    def _activate(self, manifest, previous):
        atomic_json(self.pointer, dict(manifest, previous_model_version=previous))

    def record(self, action, manifest, old_version, reason=None):
        event = {'timestamp_utc': datetime.now(timezone.utc).isoformat(), 'action': action,
                 'model_version': manifest['model_version'], 'model_sha256': manifest['model_sha256'],
                 'previous_model_version': old_version, 'mlflow_run_id': manifest['mlflow_run_id'],
                 'quality_gate': manifest['quality_gate'], 'reason': reason}
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / 'promotions.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(event, allow_nan=False) + '\n')
            f.flush()
            os.fsync(f.fileno())

    def apply(self, manifest):
        _, old = self.active()
        previous = old['model_version'] if old else None
        if manifest.get('incumbent_version') != previous:
            raise ValueError('incumbent changed since candidate evaluation')
        _, saved = self.load_version(manifest['model_version'])
        if saved != manifest:
            raise ValueError('candidate manifest differs from saved artifact')
        if not saved['quality_gate']['passed']:
            self.record('REJECT', saved, previous)
            return False
        self._activate(saved, previous)
        self.record('PROMOTE', saved, previous)
        return True

    def rollback(self):
        pointer = read_json(self.pointer)
        previous = pointer.get('previous_model_version')
        if not previous:
            raise ValueError('no previous serving model')
        _, manifest = self.load_version(previous)
        self._activate(manifest, None)
        self.record('ROLLBACK', manifest, pointer['model_version'], 'explicit_rollback')
        return manifest
