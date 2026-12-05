"""Fixed model candidates, purged chronological evaluation and inference."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.features import FEATURES, labeled_frame, latest_features


def make_model(name):
    if name == 'logistic':
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=1000, random_state=42))
    if name == 'forest':
        return RandomForestClassifier(n_estimators=200, max_depth=3, min_samples_leaf=30, random_state=42, n_jobs=1)
    raise ValueError(f'unknown model {name}')


def training_rows(bars):
    return labeled_frame(bars).dropna(subset=FEATURES + ['label', 'label_date'])


def chronological_split(rows):
    n = len(rows)
    a, b = int(n * .6), int(n * .8)
    if min(a, b-a, n-b) < 30:
        raise ValueError('insufficient chronological samples')
    train = rows.iloc[:a]
    val = rows.iloc[a:b]
    test = rows.iloc[b:]
    # Labels are observations too; exclude any crossing a partition boundary.
    train = train[train.label_date < val.index[0]]
    val = val[val.label_date < test.index[0]]
    return train, val, test


def fit_model(name, rows):
    if rows.label.nunique() != 2:
        raise ValueError('training requires both classes')
    return make_model(name).fit(rows[FEATURES], rows.label.astype(int))


def probabilities(model, x):
    p = np.asarray(model.predict_proba(x[FEATURES])[:, list(model.classes_).index(1)], dtype=float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError('invalid probability')
    return p


def direction(p):
    if not np.isfinite(p) or not 0 <= p <= 1:
        raise ValueError('invalid probability')
    return 'UP' if p > .5 else 'DOWN'


def predict_latest(model, bars):
    x = latest_features(bars)
    p = float(probabilities(model, x)[0])
    return {'as_of': str(x.index[0]), 'direction': direction(p), 'probability_up': p}


def metrics(rows, p):
    y = rows.label.astype(int)
    pred = np.asarray(p) > .5
    return {'n': len(y), 'accuracy': float(accuracy_score(y, pred)),
            'balanced_accuracy': float(balanced_accuracy_score(y, pred)) if y.nunique() == 2 else None,
            'brier': float(brier_score_loss(y, p)), 'coverage': 1.0, 'up_fraction': float(y.mean())}


def describe(rows):
    return {'n': len(rows), 'first_feature_date': str(rows.index[0]),
            'last_feature_date': str(rows.index[-1]), 'last_label_date': str(rows.label_date.max())}


def evaluate(bars):
    rows = training_rows(bars)
    train, val, test = chronological_split(rows)
    scores = {'baseline60': metrics(val, val.up60)}
    for name in ('logistic', 'forest'):
        scores[name] = metrics(val, probabilities(fit_model(name, train), val))
    selected = min(('logistic', 'forest'), key=lambda name: scores[name]['brier'])
    # Freeze selection before scoring test. Refit on all labels known before test begins.
    pretest = rows[rows.label_date < test.index[0]]
    model = fit_model(selected, pretest)
    result = {'features': FEATURES, 'selection_rule': 'lowest validation Brier among supervised models',
              'splits': {'train': describe(train), 'validation': describe(val), 'test': describe(test), 'pretest_refit': describe(pretest)},
              'validation': scores, 'selected': selected,
              'test': {selected: metrics(test, probabilities(model, test)), 'baseline60': metrics(test, test.up60)}}
    result['test_brier_skill'] = 1 - result['test'][selected]['brier'] / result['test']['baseline60']['brier']
    return result
