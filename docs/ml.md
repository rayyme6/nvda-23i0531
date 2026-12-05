# ML design and evaluation

## Target and features
Predict P(next completed trading session close > current close), using only bars through the current session. Ties are DOWN. The last visible row is unlabeled but usable for inference. Ten features: 1/5/20-session returns, 5/20-session population return volatility, high-low range divided by close, open-to-close and previous-close-to-open returns, log1p volume minus trailing 20-session mean log1p volume, and clipped UP frequency over the most recent 60 matured transitions. No external feeds or price adjustment. Drop feature warmup rows for training; abstain on unavailable latest features rather than use a stale row.

## Chronological experiment
The full 1,259-bar DVC snapshot gives 1,238 labeled rows after 20 feature warmup rows and final unknown label. Split chronologically at 60% and 80%; purge one row at each boundary whose label matures in the next partition. Train 741 rows, validation 247 rows, test 248 rows. Candidate selection by lowest validation Brier among two fixed supervised models, not test performance. Logistic regression uses train-only StandardScaler, C=0.1, max_iter=1000. Forest uses 200 trees, max_depth=3, min_samples_leaf=30, one CPU. Seed 42. These are initial fixed low-complexity candidates, not a hyperparameter search. Baseline is clipped rolling UP frequency, including only transitions completed by feature date. After selecting, refit on all 989 rows with label dates before test start. Test only selected model and baseline.

## Actual results
Validation Brier: baseline 0.24825461088618986, logistic 0.2546378171455729, forest 0.24822999949340172. Selected forest. Test Brier forest 0.24974315416735152, baseline 0.24989471326164878; skill +0.00060649 (fraction), accuracy 54.44%, balanced accuracy 48.32%, coverage 100%. This is marginal skill, not a robust advantage. Do not tune using test outcomes or claim replay performance. Full report includes date boundaries, metrics, versions and canonical data SHA-256. Separate all-matured-data refit gives an offline smoke prediction on the last visible row; no known outcome, no target date supplied and no central submission. Model artifact tracking and promotion are next-stage work.

## Reproduce
Python 3.11+ recommended; pinned numerical libraries match local execution. From repo root with active venv:

    python -m pip install -r requirements.txt
    dvc pull
    python -m pytest -q
    python -m scripts.evaluate

45 tests passed locally (28 prior + 17 new). Prefix invariance, future mutation, purge boundaries, target tie/unknown, current row availability, causal baseline and valid probability contract tested. Historical test is a development holdout, not private replay. Do not interpret Brier skill as proof of returns.
