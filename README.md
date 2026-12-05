<p align="center">
  <img src="docs/assets/banner.svg" alt="NVDA Market Intelligence — reproducible ML, resilient APIs and measurable adaptation" width="100%">
</p>

<h1 align="center">NVDA Market Intelligence</h1>
<p align="center"><strong>An end-to-end MLOps system for probabilistic next-session equity forecasting.</strong></p>

<p align="center">
  <a href="https://github.com/rayyme6/nvda-23i0531/actions/workflows/ci.yml"><img alt="Build and test" src="https://github.com/rayyme6/nvda-23i0531/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/rayyme6/nvda-23i0531/actions/workflows/kubernetes.yml"><img alt="Kubernetes verification" src="https://github.com/rayyme6/nvda-23i0531/actions/workflows/kubernetes.yml/badge.svg?branch=main"></a>
  <a href="evidence/final_local_tests.txt"><img alt="74 tests passed" src="https://img.shields.io/badge/tests-74%20passed-16855b"></a>
  <a href="https://github.com/rayyme6/nvda-23i0531/pkgs/container/nvda-23i0531"><img alt="GHCR container" src="https://img.shields.io/badge/container-GHCR-4169a0?logo=docker&logoColor=white"></a>
  <img alt="Python 3.10" src="https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white">
</p>
<p align="center">
  <a href="#quick-start">Quick start</a> · <a href="#architecture">Architecture</a> · <a href="#model-evaluation">Results</a> · <a href="#verification">Evidence</a> · <a href="docs/portfolio.md">Case study</a>
</p>

> Academic engineering project (roll 23i0531). This is a historical market research simulation, not a real trading platform or investment advice.

## Overview

A containerized machine-learning service that estimates the probability of NVDA closing higher in the next trading session. The project focuses on the operational engineering around a model: reproducible data and experiments, safe model promotion, reliable event processing and observable failure recovery.

| Capability | What is implemented |
|---|---|
| **Reproducible ML** | DVC-versioned OHLCV data, ten causal features, chronological evaluation and MLflow-tracked artifacts |
| **Autonomous serving** | FastAPI inspection endpoints, authenticated replay polling, validation, prediction or justified abstention |
| **Reliable delivery** | SQLite outboxes, exact-payload retries, persistent receipts and independent evidence upload |
| **Adaptation** | Population Stability Index and matured Brier monitoring, background training, quality gate and incumbent fallback |
| **DevOps** | Docker Compose, CI tests and SHA-tagged GHCR images; Kubernetes offline deployment and horizontal replica demonstration |
| **Observability** | Prometheus, 14 Grafana panels, Alertmanager and actual Slack firing/resolved notifications |

## Try the demo

The public inspection endpoint uses an allowlisted HTTPS tunnel to the existing local Compose deployment. Verified on December 5, 2026; availability depends on the host and network. The preview is disabled during actual replay.

| Public endpoint | Description |
|---|---|
| [Health](https://rayyan-g551jw.tailadd8a7.ts.net/health) | API process health and roll number |
| [Readiness](https://rayyan-g551jw.tailadd8a7.ts.net/ready) | Active model readiness |
| [Offline preview](https://rayyan-g551jw.tailadd8a7.ts.net/prediction/preview) | Historical model inference |

Example from the [recorded HTTPS response](evidence/public_deployment.txt):

```json
{
  "as_of": "2018-02-07",
  "direction": "UP",
  "probability_up": 0.6177840364983288,
  "mode": "offline",
  "trained_through": "2017-11-08"
}
```

The example omits the model identifier for brevity. It is not a current NVDA forecast.

## Architecture

![System architecture: data, serving, lifecycle and monitoring](docs/assets/architecture.svg)

The same pinned Python image powers the API, MLflow server and one-shot Alertmanager configuration generator. Named volumes preserve model artifacts, experiment records, replay state and monitoring data. The replay worker runs only once per roll/session; offline Kubernetes replicas share a single-node persistent model store.

**Stack**

| Layer | Technologies |
|---|---|
| Data & modeling | Python, pandas, NumPy, scikit-learn, DVC |
| Serving & state | FastAPI, Uvicorn, HTTPX, SQLite |
| Experiment management | MLflow, joblib, SHA-256 artifact verification |
| Infrastructure | Docker, Compose, GitHub Actions, GHCR, Kubernetes / Kind |
| Monitoring | Prometheus, Grafana, Alertmanager, Slack |
| Public demo | Tailscale Funnel, allowlisted systemd-managed proxy |

## Quick start

Requirements: Git, Docker Engine and Docker Compose. No GPU or paid LLM API is required.

```bash
git clone https://github.com/rayyme6/nvda-23i0531.git
cd nvda-23i0531
cp -n .env.example .env
docker compose up --build -d
make verify
```

The default mode is offline: the build restores both DVC snapshots and the API loads or trains a tracked model. It does not call the instructor API. For a faster startup using an accessible published image, set `NVDA_APP_IMAGE=ghcr.io/rayyme6/nvda-23i0531:latest` privately in `.env` and run:

```bash
docker compose pull api mlflow alert-config
docker compose up --no-build -d
```

For a reproducible deployment, prefer a successful immutable `sha-<commit>` image tag from [CI](https://github.com/rayyme6/nvda-23i0531/actions). Do not commit `.env` or delete persistent volumes.

| Service | Local URL |
|---|---|
| FastAPI / Swagger | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| Alertmanager | http://localhost:9093 |

Grafana defaults to development username `admin`; change its password in the private environment. Management services are not exposed by the public inspection tunnel.

```bash
make test
make train
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/ready
curl -fsS http://localhost:8000/prediction/preview
curl -fsS http://localhost:8000/agent/status
curl -fsS http://localhost:8000/metrics
```

The latest central-attempt endpoint returns 404 until a real attempt. Offline training is a no-op for an unchanged active snapshot. For shutdown that retains state, use `docker compose down` without `-v`.

## Model evaluation

The dataset contains 1,259 historical NVDA sessions (2013–2018); an initial 1,200-row snapshot and changed 1,259-row snapshot are versioned with DVC. Logistic regression and random forest are compared using chronological validation Brier loss, with labels purged at split boundaries. The selected forest is evaluated once on the held-out test window.

![Historical Brier comparison and test accuracy](docs/assets/evaluation.svg)

| Held-out metric | Random forest | Causal baseline |
|---|---:|---:|
| Brier loss ↓ | 0.249743 | 0.249895 |
| Accuracy | 54.44% | 54.03% |
| Balanced accuracy | 48.32% | 48.87% |
| Coverage | 100% | 100% |

**Interpretation:** relative Brier skill is only 0.061%; the model does not demonstrate substantial forecasting advantage. The principal accomplishment is a reproducible and resilient ML system rather than trading performance. See the [evaluation JSON](evidence/ml_evaluation.json), [ML methodology](docs/ml.md) and [model manifest](evidence/lifecycle/model_manifest.json).

## Reliability and adaptation

```mermaid
flowchart LR
    A[Visible market snapshot] --> B{Validate}
    B -->|Invalid| C[Abstain]
    B -->|Valid| D[Drift check and inference]
    D --> E[Persist decision]
    C --> E
    E --> F[Submit and recover receipt]
    D -->|New actionable drift| G[Background retraining]
    G --> H{Quality gate}
    H -->|Pass| I[Atomic promotion]
    H -->|Fail| J[Retain incumbent]
```

No future labels are used to generate predictions. Every submitted decision is durable before transmission; transient failures retry the identical serialized payload. Operational evidence is delivered separately. Drift-triggered training is blocked until safe labeled data is available, and only a passing candidate can replace the serving model.

The statistical thresholds and quality criteria are fixed in code and justified in [DECISIONS.md](DECISIONS.md). [Replay protocol](docs/replay.md) and [monitoring details](docs/monitoring.md) explain edge cases and limitations.

## Verification

All evidence below comes from executed development checks, not illustrative claims.

| Demonstration | Observed result | Evidence |
|---|---|---|
| Local automated tests | **74 passed**, 1 dependency warning | [Test log](evidence/final_local_tests.txt) |
| CI build, Compose smoke test, publication | Passed | [CI run](https://github.com/rayyme6/nvda-23i0531/actions/runs/47493122157) |
| DVC restoration and model reload | Two snapshots restored; selected artifact reloaded | [Fresh checkout](evidence/fresh_checkout.txt) |
| MLflow lifecycle | Two genuine runs and versioned artifacts | [Run exports](evidence/lifecycle/run_exports/) |
| Mock replay | Duplicate prevention, receipt recovery, abstention and final settlement | [Receipts and traces](evidence/mock_replay/) |
| Drift adaptation | Measured shift, blocked/resumed training, promotion and rejection | [Adaptation log](evidence/mock_replay/ci_adaptation.txt) |
| Monitoring | 14 panel queries; outage firing and recovery | [Monitoring log](evidence/monitoring_slack.txt) |
| Slack delivery | Successful notification counter 2 → 3; zero failures | [Delivery log](evidence/monitoring_slack.txt) |
| Kubernetes scaling | 1 → 3 → 1 ready replicas, 12/12 service requests at each stage, same model after restart | [K8s log](evidence/kubernetes_ci.txt) · [CI run](https://github.com/rayyme6/nvda-23i0531/actions/runs/47498950200) |
| Public HTTPS | Health, readiness and historical preview responded | [Deployment log](evidence/public_deployment.txt) |

See [evidence index](evidence/README.md) for the complete reproducibility trail. The screenshot of actual Slack delivery is retained in the evidence directory; no simulated screenshot is represented as a real dashboard.

## Repository layout

```text
src/                     Data, features, model, API, agent and tracking
tests/                   Unit, integration and replay contract tests
scripts/                 Training, evaluation and verification commands
data/                    DVC pointers to versioned NVDA snapshots
dvc-store/               Packaged content-addressed data storage
monitoring/              Prometheus, Grafana and alert configuration
k8s/                     Offline Kubernetes deployment manifests
.github/workflows/       Container CI and Kubernetes verification
docs/                    Architecture, operational guides and case study
evidence/                Logs, artifacts, manifests and mock receipts
PLAN.md                  Initial plan and engineering evolution
DECISIONS.md             Design rationale, risks and debugging record
submission.json          Assessment artifact locations
```

## Reproduce the experiments

From a Python 3.10 virtual environment:

```bash
python -m pip install -r requirements-dev.txt -r requirements.txt
dvc pull
python -m scripts.verify_data
python -m pytest -q
python -m scripts.evaluate
python -m scripts.verify_lifecycle --exports-only
python -m scripts.train --demo --root evidence/lifecycle-repeat
python -m scripts.verify_lifecycle --root evidence/lifecycle-repeat
```

| Guide | Focus |
|---|---|
| [Data](docs/data.md) · [ML design](docs/ml.md) | Data versions and leakage-safe evaluation |
| [Lifecycle](docs/lifecycle.md) · [Replay](docs/replay.md) | Model provenance, gates and submission protocol |
| [Deployment](docs/deployment.md) · [Monitoring](docs/monitoring.md) | Compose, CI, metrics and Slack |
| [Kubernetes](docs/kubernetes.md) · [Availability](docs/availability.md) | Offline scaling and public inspection |
| [Portfolio case study](docs/portfolio.md) | Engineering problem, decisions and measured outcomes |

## Scope and responsible use

- Offline is the default. Authorized replay uses only instructor-provided connection configuration; never run multiple replay agents for the same roll/session.
- Private replay results, continuous seven-day uptime and multi-node high availability have not been established. The temporary Kind cluster was deleted after testing.
- Historical probabilities are uncertain and are not investment recommendations. Dataset redistribution and reuse are subject to the original provider's terms.
- Do not share credentials, webhook URLs or private replay logs. See [security guidance](SECURITY.md).

**Assessment artifacts:** [submission manifest](submission.json) · [engineering plan](PLAN.md) · [decision log](DECISIONS.md) · [challenge](challenge.md) · [AI interaction log](prompts.jsonl).
