# NVDA Market Intelligence — 23i0531

CPU-based supervised next-session NVDA direction service. Academic research simulation; not investment advice or real trading.

## Start
Requirements: Docker Engine, Docker Compose, Git. From repository root:

    cp -n .env.example .env
    docker compose up --build -d

Default offline mode needs no central credentials. The build restores both verified DVC snapshots from Git-packaged content-addressed objects. The app and MLflow server share the same pinned Python image. The app automatically loads a persisted model or trains and tracks a bootstrap version using the development data. MLflow uses a separate persistent SQLite database and artifact volume.

Replay starts automatically when `DATA_MODE=replay`, `MARKET_API_URL`, `MARKET_API_TOKEN` and `SESSION_ID` are configured. Use offline mode and local fixtures during development. Keep runtime credentials in `.env`. The [CI monitoring log](evidence/ci_monitoring.txt) records image publication, Compose startup and persistence, and the local Alertmanager route. Actual Slack firing and resolved notifications were verified locally; see [verification output](evidence/monitoring_slack.txt) and [Slack screenshot](evidence/slack_notification.png). The webhook remains private.

## Public inspection deployment

- [Health](https://rayyan-g551jw.tailadd8a7.ts.net/health)
- [Model readiness](https://rayyan-g551jw.tailadd8a7.ts.net/ready)
- [Offline prediction preview](https://rayyan-g551jw.tailadd8a7.ts.net/prediction/preview)

The existing Compose deployment is exposed through an allowlisted local proxy and Tailscale Funnel. Successful HTTPS responses were recorded on 2026-12-05 at 08:51:47 UTC in [deployment evidence](evidence/public_deployment.txt); the student subsequently reported all endpoints working. Continuous seven-day uptime is not yet established. The host must remain powered and connected; see [availability](docs/availability.md). Preview is historical offline inference, not live replay. Management interfaces and replay logs are not exposed by the proxy.

## Inspect

    docker compose ps
    curl -fsS http://localhost:8000/health
    curl -fsS http://localhost:8000/ready
    curl -fsS http://localhost:8000/prediction/preview
    curl -fsS http://localhost:8000/agent/status
    curl -fsS http://localhost:8000/metrics
    make test
    make train

The latest central-attempt endpoint returns 404 before a real attempt; the preview is offline only. The offline train command is a no-op if the snapshot is already the active version. Keep volume state with docker compose down (do not add -v).

| Service | Local URL |
|---|---|
| API and Swagger | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| Alertmanager | http://localhost:9093 |

Grafana initial username admin; change GRAFANA_ADMIN_PASSWORD in private .env. Set the approved SLACK_WEBHOOK_URL privately for delivery. Empty webhook uses a local receiver and does not demonstrate Slack delivery.

## Verification evidence

- [Local container tests](evidence/final_local_tests.txt): 74 passed, one dependency deprecation warning.
- [Local deployment](evidence/final_local_deployment.txt): healthy API and MLflow, running monitoring services and ready model.
- [Fresh checkout and portable model reload](evidence/fresh_checkout.txt).
- [Measured mock adaptation](evidence/mock_replay/ci_adaptation.txt).
- Current registry path for successful post-rename CI publications: `ghcr.io/rayyme6/nvda-23i0531`. Historical evidence retains the image names and commit IDs actually used in the checks.

## Reproduce development experiments

    python -m pip install -r requirements-dev.txt -r requirements.txt
    dvc pull
    python -m scripts.verify_data
    python -m pytest -q
    python -m scripts.evaluate
    python -m scripts.verify_lifecycle --exports-only
    python -m scripts.train --demo --root evidence/lifecycle-repeat
    python -m scripts.verify_lifecycle --root evidence/lifecycle-repeat

The service validates and archives visible NVDA bars, produces a probability from the active model, and records each submission and receipt in durable replay state. Drift analysis can queue tracked background retraining. Only a candidate that passes the quality gate becomes the active model. See [data](docs/data.md), [ML design](docs/ml.md), [lifecycle](docs/lifecycle.md), [replay](docs/replay.md), [monitoring](docs/monitoring.md), [deployment](docs/deployment.md), [plan](PLAN.md), and [decisions](DECISIONS.md).

Historical testing showed marginal probability skill. Forecasts depend on timely valid bars, and distribution shifts can degrade accuracy before there are enough matured labels to evaluate a replacement. The service does not guarantee returns. See [submission.json](submission.json) for the grading artifact locations and [challenge.md](challenge.md) for the individualized exercise status.
