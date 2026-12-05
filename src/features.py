"""Causal, close-of-session features and separately matured labels."""
import numpy as np
import pandas as pd
from src.data import validate_bars

FEATURES = ['ret1', 'ret5', 'ret20', 'volatility5', 'volatility20',
            'range_pct', 'intraday', 'overnight', 'volume_relative', 'up60']


def feature_frame(bars):
    df = pd.DataFrame(validate_bars(bars)).set_index('date')
    c = df.close
    r = c.pct_change()
    logv = np.log1p(df.volume.astype(float))
    x = pd.DataFrame(index=df.index)
    x['ret1'] = r
    x['ret5'] = c.pct_change(5)
    x['ret20'] = c.pct_change(20)
    x['volatility5'] = r.rolling(5).std(ddof=0)
    x['volatility20'] = r.rolling(20).std(ddof=0)
    x['range_pct'] = (df.high - df.low) / c
    x['intraday'] = c / df.open - 1
    x['overnight'] = df.open / c.shift(1) - 1
    x['volume_relative'] = logv - logv.rolling(20).mean()
    x['up60'] = (r.gt(0).where(r.notna()).rolling(60, min_periods=1).mean()).clip(.05, .95)
    return x.replace([np.inf, -np.inf], np.nan)


def labeled_frame(bars):
    x = feature_frame(bars)
    c = pd.Series([b['close'] for b in bars], index=x.index, dtype=float)
    future = c.shift(-1)
    x['label'] = future.gt(c).where(future.notna()).astype(float)
    x['label_date'] = pd.Series(x.index, index=x.index).shift(-1)
    return x


def latest_features(bars):
    row = feature_frame(bars).iloc[[-1]]
    if row.isna().any(axis=None):
        raise ValueError('insufficient or nonfinite latest features')
    return row
