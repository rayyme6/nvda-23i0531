import numpy as np
import pandas as pd
import pytest
from src.features import FEATURES, feature_frame, labeled_frame, latest_features
from src.model import chronological_split, direction, fit_model, predict_latest, training_rows, evaluate


def bars(n=220):
    rng = np.random.default_rng(42)
    c = 100 * np.exp(np.cumsum(rng.normal(0, .02, n)))
    return [dict(date=str(d.date()), open=float(v), high=float(v*1.01), low=float(v*.99), close=float(v), volume=100+i) for i,(d,v) in enumerate(zip(pd.bdate_range('2020-01-01', periods=n), c))]


def test_prefix_invariance():
    b = bars()
    pd.testing.assert_frame_equal(feature_frame(b).iloc[:100], feature_frame(b[:100]))


def test_future_mutation_cannot_change_past_features():
    b = bars()
    changed = [dict(x) for x in b]
    for x in changed[100:]:
        for k in ('open','high','low','close'): x[k] *= 2
    pd.testing.assert_frame_equal(feature_frame(b).iloc[:100], feature_frame(changed).iloc[:100])


def test_label_and_last_unknown():
    b = bars()
    b[1] = {**b[0], 'date': b[1]['date']}
    x = labeled_frame(b)
    assert x.label.iloc[0] == 0
    assert pd.isna(x.label.iloc[-1]) and pd.isna(x.label_date.iloc[-1])
    assert x.label.iloc[1] == int(b[2]['close'] > b[1]['close'])
    assert x.label_date.iloc[1] == b[2]['date']


def test_purge_boundaries():
    tr, va, te = chronological_split(training_rows(bars()))
    assert tr.label_date.max() < va.index[0]
    assert va.label_date.max() < te.index[0]
    assert tr.index.max() < va.index.min() < te.index.min()


def test_latest_kept_and_warmup():
    b = bars()
    assert latest_features(b).index[0] == b[-1]['date']
    assert b[-1]['date'] not in training_rows(b).index
    with pytest.raises(ValueError): latest_features(b[:10])


@pytest.mark.parametrize('p,expected', [(0,'DOWN'),(.5,'DOWN'),(.50001,'UP'),(1,'UP')])
def test_direction(p, expected):
    assert direction(p) == expected


@pytest.mark.parametrize('p', [float('nan'),float('inf'),-0.1,1.1])
def test_invalid_probability(p):
    with pytest.raises(ValueError): direction(p)


@pytest.mark.parametrize('name', ['logistic','forest'])
def test_prediction_contract(name):
    b=bars()
    m=fit_model(name, training_rows(b))
    p=predict_latest(m,b)
    assert p['as_of']==b[-1]['date'] and 0<=p['probability_up']<=1
    assert p['direction']==direction(p['probability_up'])


def test_baseline_is_causal():
    b=bars()
    x=feature_frame(b)
    i=100
    known=[b[j]['close']>b[j-1]['close'] for j in range(i-59,i+1)]
    assert x.up60.iloc[i] == pytest.approx(np.clip(np.mean(known),.05,.95))


def test_selection_ignores_test_outcomes():
    b=bars()
    report=evaluate(b)
    changed=[dict(x) for x in b]
    boundary=report['splits']['test']['first_feature_date']
    for x in changed:
        if x['date']>=boundary:
            for k in ('open','high','low','close'): x[k]*=2
    other=evaluate(changed)
    assert report['selected']==other['selected']
    assert report['validation']==other['validation']
