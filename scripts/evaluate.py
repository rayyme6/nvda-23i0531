"""Evaluate once, then fit a development model for latest-row smoke testing."""
import argparse
import json
from pathlib import Path
import sklearn
import pandas as pd
import numpy as np
from src.data import load_csv, snapshot_sha256
from src.model import evaluate, fit_model, training_rows, predict_latest


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', default='data/nvda.csv')
    p.add_argument('--output', default='evidence/ml_evaluation.json')
    a = p.parse_args()
    bars = load_csv(a.data)
    report = evaluate(bars)
    report['data_sha256'] = snapshot_sha256(bars)
    report['versions'] = {'sklearn': sklearn.__version__, 'pandas': pd.__version__, 'numpy': np.__version__}
    rows = training_rows(bars)
    model = fit_model(report['selected'], rows)
    report['offline_smoke_prediction'] = predict_latest(model, bars)
    report['offline_trained_through'] = str(rows.label_date.max())
    path = Path(a.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
