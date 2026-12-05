# Data pipeline and versioning

The provided all_stocks_5yr.csv includes 619,040 rows and 505 tickers. Filter Name=NVDA and preserve the supplied prices and volumes, without further adjustment. The resulting 1,259 records span 2013-02-08 through 2018-02-07. The adjustment basis is unverified; confirm compatibility with the instructor before replay. Strict validation rejects malformed data, duplicate/out-of-order dates, nonpositive or nonfinite prices, inconsistent OHLC, and negative/nonintegral volume. Zero volume and calendar gaps are allowed. CSV strings are parsed explicitly; replay JSON must use numeric types. Hash raw replay bars before normalization.

The initial snapshot contains 1,200 rows through 2017-11-10; the updated snapshot includes all 1,259 rows through 2018-02-07. Both derive from the supplied CSV, not replay data. This is a chronological development simulation, not evidence of live retrieval or a training run. The full snapshot is the offline dataset. SHA-256 and MD5 are recorded in evidence/data_manifest.json.

## Reproduction
From repository root (Python 3.10+):

    python -m pip install -r requirements-dev.txt
    python -m scripts.prepare_data /path/to/all_stocks_5yr.csv
    python -m pytest -q

DVC 3 file pointers and matching content-addressed local storage were prepared. DVC itself was unavailable in the sandbox; pointers were constructed from actual bytes, and both objects were independently checked with MD5 and SHA-256. The objects are not yet in GitHub. Generate and publish them from the original CSV or copy the supplied stage archive into the repo, then run:

    dvc add data/nvda_initial.csv data/nvda.csv
    dvc push
    dvc status -c
    dvc pull --force
    python -m scripts.verify_data

Commit data/*.dvc, .dvc/, dvc-store/ and the manifest. Data CSVs are ignored by Git; the DVC remote objects are intentionally Git-tracked to provide instructor access without external credentials. Keep the source CSV outside the repository. Verify from a fresh clone with dvc pull and python -m scripts.verify_data. The 28 data tests passed locally; fresh-clone DVC retrieval is still pending.
