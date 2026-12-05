# NVDA Market Intelligence — Initial Engineering Plan

## Objective
Build a CPU-friendly, reproducible and autonomous MLOps service that estimates the probability of NVDA closing higher on the next trading session. Deliver an operational API and Docker Compose deployment, not a notebook.

## Scope and constraints
- Four-hour development window (240 minutes); later instructor-controlled replay.
- Offline development using only the instructor CSV and local test fixtures; no central API calls.
- Replay uses authenticated polling, authoritative snapshots, server-provided target dates and automatic submissions.
- No future leakage, hardcoded predictions, external market feeds, committed secrets or post-freeze policy tuning.
- Required stack: Python/scikit-learn, DVC, MLflow, FastAPI, Docker Compose, GitHub Actions, Prometheus, Grafana and Alertmanager-to-Slack.

## Proposed architecture
CSV / replay API -> validation and snapshot archive -> causal features -> versioned classifier -> prediction -> durable submission outbox.
A policy-driven agent coordinates fetch, validation, drift checks, prediction, submission and asynchronous retraining. MLflow tracks experiments; DVC tracks data snapshots; persistent storage retains models, receipts and evidence. Prometheus scrapes FastAPI metrics; Grafana visualizes them; Alertmanager routes alerts to Slack.

## Time budget
| Minutes | Work | Acceptance evidence |
|---|---|---|
| 0–15 | Plan, decisions, repository setup | Initial plan and risk register committed |
| 15–45 | Data ingestion, validation, DVC | Valid/invalid fixture tests and two reproducible snapshots |
| 45–85 | Features, training, evaluation, MLflow | Chronological evaluation, real run artifacts and model manifest |
| 85–130 | API, agent, replay client, persistence | Mock replay, idempotent payloads and receipts, required endpoints |
| 130–165 | Drift, retraining, promotion | Tested promotion, rejection and blocked/restarted retraining |
| 165–195 | Compose, monitoring and Slack | Healthy stack, scraped metrics, dashboard and delivery evidence |
| 195–220 | CI/CD and integration testing | Passing tests, image build and versioned publication |
| 220–240 | Challenge, verification and submission | Challenge evidence, prompt log, final SHA and submission manifest |

The exercise will be handled when issued; reserve time from the current milestone if necessary. This is a proposed schedule, not a claim of completed work.

## Engineering sequence
1. Commit this initial plan and decisions.
2. Add project scaffold, environment template and secret exclusions.
3. Implement and test data validation before training.
4. Implement leakage-safe features and chronological evaluation; compare a causal historical-frequency baseline and CPU-friendly classifiers using Brier loss.
5. Track actual data versions and model runs; load an immutable serving artifact.
6. Implement local API and durable replay state, including exact-payload retries and separate evidence outbox.
7. Implement drift policy and background retraining with measurable promotion gates and incumbent fallback.
8. Containerize, monitor, test against local mock, publish image and verify reproducibility.
9. Record individualized exercise, prompt evidence, limitations and final submission metadata.

## Definition of done
- Offline mode runs without central credentials; replay starts automatically with configuration only.
- Required endpoints, tests, data/model provenance, monitoring and lifecycle evidence work.
- Valid events yield timely predictions; unsafe data yields justified abstention; duplicates retain original payloads.
- Drift alerts trigger retraining; failed candidates cannot replace serving model.
- Compose boot, CI, registry publication, Slack delivery and persistence are verified with actual evidence.
- Final source and thresholds are frozen and repository is instructor-accessible.

## Plan evolution
Initial plan recorded before implementation. Subsequent changes will be appended with reason, evidence and associated commit. No execution or test results have been claimed yet.

## Open dependencies
Instructor historical CSV, actual roll number confirmation, Slack test destination, and individualized exercise are not yet available or verified in this repository. Replay credentials are expected only at the later session.

## Evolution — data pipeline
The supplied input is a multi-stock CSV rather than NVDA-only. Filtered 1,259 NVDA sessions from 619,040 source records; chose a 1,200-row initial prefix and full updated snapshot. Ingestion and validation implemented; 28 local tests passed. DVC metadata and content objects prepared, but actual DVC execution and publishing objects to GitHub are pending because DVC is unavailable and direct Git network access failed in the execution environment. See docs/data.md.

## Evolution — ML design and evaluation
Data reproducibility blocker resolved by student's local DVC verification and successful fresh clone at 73bd874 (screenshot: 2 files fetched and both SHA-256 checks passed). Implemented ten causal features, two supervised candidates, causal baseline and purged chronological split. Selected shallow random forest on validation Brier, evaluated on independent historical test. 45 tests passed locally. Historical skill is marginal; no further tuning on test data. Next: actual MLflow runs, model artifact lineage, promotion/fallback and serving reload.

## Evolution — experiment/model lifecycle
Added fixed chronological candidate quality gate, immutable hash-verified model artifacts, atomic active manifest, prior-version rollback and MLflow tracking/export code. Both historical candidate gates passed locally, 54 tests passed including promotion/rejection/fallback. Actual MLflow installation failed in sandbox; student must run the two genuine runs and verifier on the local machine. Agent integration, concurrent lifecycle coordination and central evidence remain pending.

## Evolution — deployment foundation
Parallelized DevOps implementation while student MLflow dependencies download slowly. Offline FastAPI inspection service, shared Python image, verified packaged dataset restore, Compose services, monitoring provisioning and GitHub Actions GHCR workflow added. Sandbox restored both data objects and passed 58 API/core tests; CI queued. Actual Compose boot, MLflow integration and image publication still need verification. Replay agent and measured adaptation remain separate next work.

## Evolution — autonomous replay agent
CI run 47491852208 succeeded: 59 tests including real MLflow integration, Compose API/MLflow startup and restart, versioned GHCR push. Added replay worker, separate evidence outbox, durable state, canonical snapshot archive, drift checks and asynchronous tracked retraining. Added local HTTP contract tests; results pending CI. Next: verify agent tests and monitoring/adaptation, real Slack delivery, submission and prompt evidence.

## Evolution — monitoring/adaptation
Replay CI green: 68 tests and SHA image published. Freeze drift profile with fitted model; add measured gauges and dashboard queries, local fault injection plus actual MLflow adaptation fixtures. Full monitoring CI and approved Slack delivery pending verification.

## Evolution — final verification and optional Kubernetes
Local Compose passed 74 tests; Slack firing/resolved delivery and API recovery confirmed. Renamed repository and updated manifest. Instructor clarification recorded in challenge.md. Optional Kind offline deployment and scaling verified in Actions run 47498950200: one to three ready replicas, 12/12 concurrent requests per stage, common model version persisted after restart. The temporary cluster is not seven-day hosting; live availability requirement remains to be clarified and arranged.
