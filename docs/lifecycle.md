# Experiment and model lifecycle

## Model and quality policy
Reuse the fixed shallow Random Forest selected in the ML experiment. Bootstrap uses the trailing 60 labeled examples; updates use the trailing 30. Fit only rows whose labels mature strictly before the validation window. The incumbent must also have a fitting cutoff before validation starts. Require >=200 training examples, both training classes, >=5 examples per validation class, full coverage and finite probabilities. Candidate Brier must be <= causal baseline Brier + 0.02 and <= incumbent Brier when one exists. The small baseline margin is an operational bootstrap tolerance, not a guarantee of skill. An update needs at least one newly matured observation after the incumbent snapshot. A later update can reuse some prior validation examples to keep small replay windows usable; this is an operational check, not an independent estimate of skill. Insufficient support raises InsufficientData; the future agent must persist the blocked request and retry automatically as new labels mature. Thresholds are source constants; no runtime override.

Deploy the exact validated fitted model, not a post-gate refit. Model version derives from the genuine MLflow run ID. Each immutable directory has model.joblib and manifest.json; the manifest records actual serialized-file SHA-256, both input and fitting data hashes, DVC object MD5, training cutoff, validation metrics, run ID, feature names and scikit-learn version. The active manifest at evidence/lifecycle/model_manifest.json points to the currently selected version; model_path is relative to that lifecycle root. Atomic replacement and hash/environment checks support restart and fallback to the previous version if loading fails. A failed gate leaves the active pointer unchanged. The store currently assumes one writer; the agent must serialize training/promotion and coordinate fallback with concurrent readers. Only deserialize trusted local artifacts. Actual central lifecycle evidence delivery is a later task.

## Local core verification (sandbox, not MLflow)
Initial: train 1118, cutoff 2017-08-16, validation 60 from 2017-08-17; Brier 0.24949119305434844 vs baseline 0.2447685185185185, pass. Update: train 1207, cutoff 2017-12-21, validation 30 from 2017-12-22; candidate Brier 0.22942702588090177 vs incumbent 0.23056626550358444 and baseline 0.23703703703703702, pass. Both use already inspected historical development data, not private replay. Latest updated-model smoke prediction P(UP)=0.618081823164732, with no known future label. 54 tests passed in 3.13s, including actual serialized promotion/reload, a deliberately poor trained DummyClassifier rejection (test only), corruption fallback, explicit rollback, insufficient data, and invalid metric rejection. Tests use temporary storage and the real two DVC snapshots. No fabricated run IDs or MLflow artifacts: unit-test IDs are explicitly test-only.

## Genuine MLflow execution on student machine
MLflow 2.22.2 was unavailable from the sandbox package index, so the real tracking integration must be run locally. Keep Python 3.10-compatible ML dependencies. From repository root with the existing venv active:

    python -m pip install -r requirements.txt
    dvc pull
    python -m pytest -q
    python -m scripts.train --demo
    python -m scripts.verify_lifecycle

The demo needs a fresh evidence/lifecycle directory. For another experiment use --root evidence/lifecycle-repeat on both scripts. Default local file tracking uses evidence/lifecycle/mlruns; optionally set MLFLOW_TRACKING_URI to a running tracking server before both commands. MLflow logs actual model parameters, validation metrics, lineage, the exact artifact and its manifest. The verifier reads real runs, downloads and compares artifact SHA-256, and reloads the active model. Local tracking UI:

    mlflow ui --backend-store-uri "$PWD/evidence/lifecycle/mlruns" --host 127.0.0.1 --port 5000

Open http://localhost:5000. Keep the raw local MLflow store for inspection; portable run_exports/*.json are read back from the real client, not hand-written, and the matching model bytes and manifests can be committed with promotions.jsonl and model_manifest.json for grading. Do not commit credentials or a private external tracking URI. The default local store is ignored because it contains machine-specific artifact paths and duplicates the exported models. If necessary provide the instructor access to the original local tracking store or export it separately. Actual MLflow run IDs and deployed manifest are pending execution, not present in this commit.
