# NVDA Market Intelligence — 23i0531

CPU-based supervised next-session NVDA direction service. Academic research simulation; not investment advice or real trading.

## Start
Requirements: Docker Engine, Docker Compose, Git. From repository root:

    cp -n .env.example .env
    docker compose up --build -d

Default offline mode needs no central credentials. The build restores both verified DVC snapshots from Git-packaged content-addressed objects. The app and MLflow server share the same pinned Python image. The app automatically loads a persisted model or trains and tracks a bootstrap version using the development data. MLflow uses a separate persistent SQLite database and artifact volume.

**Current milestone:** offline inspection API and autonomous replay agent implemented. Replay starts automatically with valid connection configuration; use local fixtures only until the instructor's later session. Docker boot, registry publication, mock replay and actual Slack delivery must be verified.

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

## Reproduce development experiments

    python -m pip install -r requirements-dev.txt -r requirements.txt
    dvc pull
    python -m scripts.verify_data
    python -m pytest -q
    python -m scripts.evaluate
    python -m scripts.train --demo
    python -m scripts.verify_lifecycle

See [data](docs/data.md), [ML design](docs/ml.md), [lifecycle](docs/lifecycle.md), [deployment](docs/deployment.md), [plan](PLAN.md), and [decisions](DECISIONS.md). The historical test shows only marginal probability skill. Private replay performance is unknown. Model outputs are uncertain.
