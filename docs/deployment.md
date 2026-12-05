# Deployment and CI/CD

## Architecture
One shared image (Python 3.10) for API, MLflow tracking server and the one-shot Alertmanager config generator; official pinned Prometheus, Alertmanager and Grafana images. Internal Compose DNS connects api -> mlflow:5000, prometheus -> api:8000 and alertmanager:9093, Grafana -> prometheus:9090. Only inspection API binds host port 8000 on all interfaces; development dashboards and tracking bind localhost. The application evidence, MLflow DB/artifacts, Prometheus TSDB, Grafana, and Alertmanager state use separate named volumes. The secret config volume is accessible only to the local trusted Docker environment. Raw webhook credentials are never committed or logged. Empty Slack URL uses local-only receiver.

The image copies DVC pointers, Git-packaged DVC remote and manifest; scripts.restore_packaged verifies MD5, SHA-256, canonical hash and row count before copying snapshots. This avoids reinstalling DVC in the image. DVC commands are still available in the development venv and were verified previously. Application dependencies are pinned, compatible with the student Python 3.10 setup; runtime image includes pytest for the required test command. The same MLflow client and server versions are used rather than mixing with the preexisting v3.18.0 image.

## Commands and verification
Copy .env.example to private .env if it does not exist. Set DATA_MODE=offline during development. Do not run a host MLflow UI on port 5000 while Compose uses that port.

    docker compose config --quiet
    docker compose up --build -d
    docker compose ps
    make test
    make train
    make verify
    curl -fsS http://localhost:8000/prediction/preview

Inspect Prometheus targets for api and alertmanager; Grafana provisions the NVDA Operations dashboard. Replay metrics are initialized to zero before events; the agent will wire real event observations next. Slack delivery must be independently verified with a real alert and redacted evidence.

For a persistence check, record model_version from /ready, run docker compose down and then docker compose up -d, wait for health and verify the version is unchanged. Never delete the named volumes during the assessed replay. To export model evidence from a running stack: docker compose cp api:/evidence/lifecycle evidence/compose-lifecycle (only commit reviewed, nonsecret artifacts).

## CI and image
Every push/PR builds the image and runs the tests inside it; successful main pushes publish ghcr.io/<lowercase owner/repo>:sha-<full commit SHA> and latest. GitHub-provided GITHUB_TOKEN authenticates, not a repository secret. Registry package visibility is controlled by GitHub; if private the evaluator requires read access. The workflow is not proof of successful publication until a green run and package tag exist.

To avoid repeating a slow local dependency download after a successful image publication, set NVDA_APP_IMAGE in .env to the exact published tag, then docker compose pull api mlflow alert-config and docker compose up --no-build -d. If image access requires authentication, use your own authorized GitHub registry login without committing credentials. The mandatory docker compose up --build -d path remains supported.

## Evidence status
Sandbox restored both packaged data objects, verified actual offline API endpoints with a real fitted model and injected startup trainer, and ran 58 tests successfully. Docker daemon and MLflow unavailable in sandbox. CI was queued; Compose boot, registry publication and real tracking integration must be verified. The extra MLflow integration test is skipped only where MLflow is absent; image installs MLflow so CI exercises real two-snapshot runs. Replay mode deliberately reports not implemented until agent integration, so do not claim unattended replay or operational monitoring from this milestone.
