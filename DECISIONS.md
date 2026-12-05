# Engineering decisions and risk register

Status: initial proposals before implementation; thresholds and choices must be verified against development data and frozen before submission.

| Decision | Alternative | Rationale / trade-off |
|---|---|---|
| FastAPI and a policy-driven Python agent | Flask, Airflow or LLM agent | Typed API contracts and lightweight continuous polling; explicit decisions are testable and require no paid services. Background training must not block polling. |
| Logistic regression as initial candidate; compare shallow tree ensemble and causal frequency baseline | Deep neural network | CPU-friendly probability estimates, limited daily observations, lower complexity. Choose by chronological Brier score, not assumed superiority. |
| Lagged returns, rolling volatility, price range and relative volume | Raw prices or future-derived indicators | Causal, scale-aware features may be more stable; rolling warm-up and missingness require explicit checks. |
| Chronological train/validation/test splits with boundary label purge | Random split | Prevent future information and next-session label crossing into earlier partitions. Fit preprocessing only on training data. |
| Strict OHLCV validation and authoritative snapshot reconciliation | Blind append or imputation | Reject unsafe snapshots and preserve corrections and raw evidence; avoid fabricating observations. |
| DVC data snapshots and MLflow runs | Unversioned files and notebook output | Reproducible data lineage and actual candidate metrics; export or package artifacts for evaluator access. |
| SQLite durable outbox and immutable model artifacts | In-memory event state | Exact-payload retries, restart safety and atomic serving pointer; single writer/transaction handling must be tested. |
| Feature distribution drift plus matured prediction error monitoring | Fixed retraining schedule alone | Detect input and performance changes; proposed PSI and Brier monitoring require minimum samples and validated thresholds. Malformed data is a quality failure, not drift evidence. |
| Background retraining and chronological candidate/incumbent comparison | Automatically deploy every candidate | Maintain timely service and reject degradation. Compare on identical unseen labeled examples; require finite probabilities, minimum support and a Brier-based gate. Final numeric criteria pending development evaluation. |
| Docker Compose and Prometheus/Grafana/Alertmanager | Manual services or Kubernetes-first deployment | Reproducible required stack with persistent state and real Slack alert delivery; Kubernetes is optional bonus only. |

## Risk register
| Risk | Mitigation | Verification planned |
|---|---|---|
| Target leakage | Shift label by one observed session, drop unknown last target, purge split boundary | Feature and label tests |
| Incorrect target date | Use instructor next_session, not calendar arithmetic | Weekend fixture |
| Invalid or corrected bars | Strict validation, archive originals, reconcile latest authoritative window | Invalid OHLC, duplicate, repaired snapshot tests |
| Timeout or duplicate prediction | Persist exact payload before POST; retry within deadline; store receipt | Mock timeout/restart/conflict tests |
| Retraining blocks event processing | Separate worker; serving incumbent remains available | Concurrent replay test |
| Poor candidate or insufficient labels | Fixed measurable gate, retain incumbent, persist blocked request and resume | Promotion/rejection/blocked tests |
| Drift false positives | Minimum windows and alert deduplication; evaluate on development fixtures | Stable and shifted synthetic fixture tests |
| Secret exposure | Private .env, ignored secrets, redacted logs, CI registry credentials | Git and log inspection |
| Lost artifacts | Persistent volumes, SHA-256 manifests, accessible DVC cache and MLflow export | Restart and fresh retrieval tests |
| Missing operational evidence | Separate durable evidence outbox, real Slack delivery check | Receipt and alert test evidence |
| Deadline overruns | Prioritize mandatory functionality; reserve time for integration and submission | Milestone review |

## Debugging and decision evolution
Record each actual issue with date, symptom, reproduction, root cause, fix, verification result and commit reference. No bugs or successful tests are claimed at this stage.

## Limitations
Daily NVDA direction is noisy; probability estimates are uncertain and do not guarantee returns. Model and drift choices remain hypotheses until evaluated. The system is for simulated research, not trading.

## Data pipeline verification and debugging — 2026-12-05
- Input discrepancy: seven-column multi-ticker input instead of six-column NVDA CSV. Inspected header and ticker counts, filtered NVDA, retained source price/volume basis. No duplicate dates, missing values or invalid OHLCV in the 1,259 selected records. Adjustment basis remains unverified.
- Snapshot policy: chronological prefix of 1,200 records and full 1,259 records; no fabricated changes. SHA-256, canonical SHA-256 and MD5 recorded in evidence/data_manifest.json.
- Strict replay JSON numeric types; CSV explicitly parsed; zero volume allowed. Chronological dates rejected if duplicated or reversed. Canonical replay hash uses raw values before normalization.
- Verification: python -m pytest -q returned 28 passed in 0.07s; both CSVs and packaged objects checked against hashes. Ingestion commit 1cfdb5d; tests and pointers 32f61ac.
- Blocker: DVC missing; pip install failed with no available distribution in sandbox; direct git failed DNS resolution. Used GitHub connector for source commits and prepared a local package of DVC 3-format objects. Do not claim DVC pull or a fresh-clone test succeeded until run on a network-enabled development machine. Publish packaged storage and verify retrieval as documented in docs/data.md.

## ML design verification — 2026-12-05
- DVC blocker resolved: student's terminal showed successful dvc add/push/status/pull, 28 tests passed and fresh clone retrieval of 2 files with both SHA-256 checks; commits 3162100 and 73bd874. Earlier pending note is superseded.
- Selected 10 scale-aware causal OHLCV features; 20-session warmup. Zero volume handled via log1p. Last visible row is unlabeled but remains available to predict.
- Used chronological 60/20/20 with two boundary purges and train-only scaling for logistic. Prefix invariance and future perturbation tests passed; target ties DOWN and latest label unknown. Fixed seed 42.
- Compared regularized logistic and shallow forest to causal 60-transition baseline. Forest validation Brier 0.248230 vs logistic 0.254638 and baseline 0.248255; selected forest before test. Pretest refit used 989 matured rows. Test Brier 0.249743 vs 0.249895 baseline, skill 0.00060649 fraction, accuracy 54.44%, balanced accuracy 48.32%. Improvement is marginal, not evidence of robust market prediction. Keep test untouched for selection and report weakness; no claims about private replay.
- 45 tests passed in 1.74s in execution environment with pinned packages. Code commit 43dc8fb; evaluation and tests 22304b9. Full-data offline smoke prediction is distinct from holdout metrics, not a submitted replay forecast. Actual artifact registration and serving lifecycle remain pending.

## Local dependency compatibility — 2026-12-05
- Symptom: pip install -r requirements.txt failed with no matching distribution for numpy==2.3.5 on the student's environment.
- Fix: pin numpy==2.2.6, pandas==2.2.3 and scikit-learn==1.7.2 for Python 3.10 compatibility (commit 179a705).
- Verification: student's screenshot shows successful evaluation, unchanged displayed Brier skill and offline prediction, and successful GitHub push. The pytest summary is not visible in this screenshot; capture a fresh local test log to verify it separately.
- Use the updated requirements.txt for later container and lifecycle work.

## Lifecycle engineering — 2026-12-05
- Student screenshot confirms all 45 tests passed on compatible Python 3.10 environment (4.08s). Lifecycle uses fixed forest model and actual chronological fitting cutoffs, with 60-label bootstrap and 30-label update windows, >=200 training examples and >=5 validation labels per class. Candidate Brier <= baseline +0.02 and <= incumbent on identical validation rows. No post-gate refit. Reused historical validation windows are development-only; a later rolling gate may reuse prior validation observations, so it is not independent predictive skill.
- Core execution: initial Brier 0.249491 vs baseline 0.244769; update Brier 0.229427 vs incumbent 0.230566, baseline 0.237037. Both gates pass. Actual promotion, rejected trained dummy candidate, artifact reload, corruption fallback, explicit rollback and blocked support tested. 54 tests passed in 3.13s (sandbox numpy 2.3.5, pandas 2.2.3, sklearn 1.8.0, joblib 1.5.3); rerun in pinned student environment.
- Tracking design: MLflow actual run ID identifies immutable joblib bytes; log parameters, scores, hashes, DVC MD5 and artifact. Active pointer atomically replaced only after successful logging and quality pass. Export actual run metadata for portable evidence; preserve local raw tracking store. Single-writer assumption must be addressed in agent integration.
- Blocker: pip install mlflow==2.22.2 returned no matching distribution in sandbox (no available package). Real tracking runs, artifact downloads and run IDs remain unverified until student runs scripts.train --demo and scripts.verify_lifecycle. No fake runs were created. See docs/lifecycle.md. Commit 04e0af3 adds implementation.

## Deployment engineering — 2026-12-05
- Student environment: Ubuntu 22.04.5 LTS, Docker daemon working, Compose v5.6.0, 8 CPUs, 15.51 GiB RAM. Grafana 10.1.2 cached; Prometheus v2.55.1 and Alertmanager v0.27.0 downloaded successfully. Slow pip downloads motivated parallelizing deployment before MLflow verification.
- Use one pinned Python image for API, MLflow and alert config initialization; no client/server version mismatch with preexisting MLflow 3.18.0 image. Named volumes separate operational evidence from experiment DB/artifacts and monitoring state. Restore packaged DVC objects in build with MD5, SHA-256, canonical SHA-256 and row checks, eliminating DVC runtime installation. GitHub Actions builds/tests and publishes SHA-tagged GHCR image using GITHUB_TOKEN.
- Offline API tests passed: 58 tests in 3.88s (sandbox FastAPI 0.128.2, sklearn 1.8.0). Actual fitted model used, injected startup trainer because MLflow not installed. Both DVC objects restored. No Docker daemon here; no Compose boot or registry publication claimed. First CI workflow queued after 338c548; actual result pending. Added real MLflow integration test for installed environments. API starts offline without central contact and explicitly marks replay unsupported until agent integration. Metrics are real initialized collectors but event updates not yet wired.

## CI debugging — 2026-12-05
- First Actions run 47491607346 at 338c548 built the image, ran 58 tests successfully (3.16s), validated Compose, authenticated to GHCR with Packages: write, but registry denied the image push after uploading layers. Evidence: evidence/ci_first_run.txt. Publication is not complete.
- Added OCI source label to link the container package with this repository, following GitHub package access guidance. Cause of denial is not yet confirmed; if it recurs, inspect package settings and grant this repo Actions write access, or use an authorized Docker Hub registry. No credentials committed. Added actual Compose API/MLflow boot and restart smoke test to CI; results pending.

## Replay engineering — 2026-12-05
- GHCR issue resolved after OCI label change: Actions run 47491852208 green, 59 tests (including genuine MLflow integration), API/MLflow Compose startup and persisted version after restart, SHA-tag and latest published. See evidence/ci_success.txt. Full monitoring stack boot not established by this smoke test.
- Deterministic agent chooses tools by server phase and validated input, uses SQLite per session for exact-payload outboxes and delayed outcome settlement, archives all raw responses and replaces covered history with authoritative window. Separate evidence worker prevents evidence upload delaying predictions. Retraining worker is asynchronous and locks lifecycle writers. Fixed preliminary drift thresholds are in src/drift.py; add measured drift tests next. Mock HTTP tests added; no central API access or replay skill claimed. CI verification pending.

## Monitoring engineering
Freeze fitted quantile bins and counts in candidate manifest so corrected market history cannot rewrite the reference. PSI threshold 0.25 across >=2 features with 120 reference/30 recent independent samples and 0.5 pseudocount; active-model matured Brier excess >=0.05 over 20 outcomes. NaN denotes unavailable measurements. Fixed thresholds are engineering heuristics, not proven statistical significance. Added independent local distribution shift and synthetic matured-error fixtures, actual MLflow adaptation promotion/rejection and blocked resume. CI 47492589935 passed 68 tests; new tests and full stack check pending. Real Slack destination must be provided locally; no delivery fabricated.

## Submission verification and AI reflection

The assistant first attempted the test suite in the existing host virtual environment. Collection failed because HTTPX was absent and the installed FastAPI and Starlette differed from the deployment pins. GitHub Actions provided the relevant comparison by building from the pinned requirements and running all 74 tests. Its job log also confirmed Compose persistence, all 14 dashboard queries, the local Alertmanager route and GHCR publication. The local MLflow export was checked independently by downloading both tracked artifacts, comparing their hashes and reloading the selected model.

`prompts.jsonl` quotes the available assistant conversation. Its timestamps record when the entries were written. Earlier lab turns require the original transcript to expand the log.

## Final local verification and repository naming — 2026-12-05
- Student verified actual Slack firing/resolved notifications, notification count 2 to 3 with zero failures, and API recovery; commit 27b2f0c. Local container test rerun: 74 passed, one dependency deprecation warning, 37.69s; healthy deployment evidence commit dbaf2fe.
- Student renamed public repository to `rayyme6/nvda-23i0531`. Updated submission URL, OCI source label, example registry reference and current documentation. Historical run evidence remains unchanged; preserve running containers and existing local image until new package publication is verified. Individualized challenge and authorized private replay remain pending.

## Kubernetes bonus verification
The initial run 47498922043 scaled successfully but failed on restart verification because the test selected a completed pod (cannot exec into a container in a completed pod; current phase is Succeeded). Commit 08de000 filters terminating/unready pods. Corrected run 47498950200 completed successfully; actual logs in evidence/kubernetes_ci.txt. Offline replicas only, same node and shared PVC; no replay scaling or multi-node availability claimed.
