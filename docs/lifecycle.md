# Experiment and model lifecycle

## Model and quality policy
Reuse the fixed shallow Random Forest selected in the ML experiment. Bootstrap uses the trailing 60 labeled examples; updates use the trailing 30. Fit only rows whose labels mature strictly before the validation window. The incumbent must also have a fitting cutoff before validation starts. Require >=200 training examples, both training classes, >=5 examples per validation class, full coverage and finite probabilities. Candidate Brier must be <= causal baseline Brier + 0.02 and <= incumbent Brier when one exists. The small baseline margin is an operational bootstrap tolerance, not a guarantee of skill. An update needs at least one newly matured observation after the incumbent snapshot. A later update can reuse some prior validation examples to keep small replay windows usable; this is an operational check, not an independent estimate of skill. Insufficient support raises InsufficientData; the future agent must persist the blocked request and retry automatically as new labels mature. Thresholds are source constants; no runtime override.

Deploy the exact validated fitted model, not a post-gate refit. Model version derives from the genuine MLflow run ID. Each immutable directory has model.joblib and manifest.json; the manifest records actual serialized-file SHA-256, both input and fitting data hashes, DVC object MD5, training cutoff, validation metrics, run ID, feature names and scikit-learn version. The active manifest at evidence/lifecycle/model_manifest.json points to the currently selected version; model_path is relative to that lifecycle root. Atomic replacement and hash/environment checks support restart and fallback to the previous version if loading fails. A failed gate leaves the active pointer unchanged. The store currently assumes one writer; the agent must serialize training/promotion and coordinate fallback with concurrent readers. Only deserialize trusted local artifacts. Actual central lifecycle evidence delivery is a later task.

## Local core verification (sandbox, not MLflow)
Initial: train 1118, cutoff 2017-08-16, validation 60 from 2017-08-17; Brier 0.24949119305434844 vs baseline 0.2447685185185185, pass. Update: train 1207, cutoff 2017-12-21, validation 30 from 2017-12-22; candidate Brier 0.22942702588090177 vs incumbent 0.23056626550358444 and baseline 0.23703703703703702, pass. Both use already inspected historical development data, not private replay. Latest updated-model smoke prediction P(UP)=0.618081823164732, with no known future label. 54 tests passed in 3.13s, including actual serialized promotion/reload, a deliberately poor trained DummyClassifier rejection (test only), corruption fallback, explicit rollback, insufficient data, and invalid metric rejection. Tests use temporary storage and the real two DVC snapshots. No fabricated run IDs or MLflow artifacts: unit-test IDs are explicitly test-only.

## Genuine MLflow execution on student machine
Both historical snapshots were trained through MLflow 2.22.2, and both candidates passed their gates. The run exports, immutable model files, active manifest and promotion log are in `evidence/lifecycle/`. The active manifest identifies the updated snapshot and its validation Brier loss of 0.22941 versus 0.23057 for the incumbent. See `evidence/lifecycle_verification.txt` for the tracking-store and artifact verification. After restoring the DVC data, a fresh clone can verify the portable exports and load the model with `python -m scripts.verify_lifecycle --exports-only`.

To reproduce the two runs with a fresh local tracking store, use Python 3.10 and run:

    python -m pip install -r requirements.txt
    dvc pull
    python -m pytest -q
    python -m scripts.train --demo --root evidence/lifecycle-repeat
    python -m scripts.verify_lifecycle --root evidence/lifecycle-repeat

The demo needs a fresh lifecycle directory. File tracking uses `mlruns/` under the chosen root by default. Set `MLFLOW_TRACKING_URI` before both commands to use a running tracking server. MLflow logs parameters, validation metrics, lineage, the exact artifact and its manifest. The verifier reads the run records, downloads and compares artifact SHA-256, and reloads the active model. To inspect the local lab runs on the machine that created them:

    mlflow ui --backend-store-uri "$PWD/evidence/lifecycle/mlruns" --host 127.0.0.1 --port 5000

Open http://localhost:5000. The exported JSON comes from the MLflow client. The local file store contains absolute paths and duplicate artifacts, so it is excluded from Git. Compose uses its own tracking store and evidence volume. Its live model version is available from `/ready`, and its manifest is at `/evidence/lifecycle/model_manifest.json` inside the API container.
