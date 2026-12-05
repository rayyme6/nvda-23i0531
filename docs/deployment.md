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

Inspect Prometheus targets for API and Alertmanager. Grafana provisions the NVDA Operations dashboard. The replay listener updates metrics from actual validation, predictions, drift and retraining. See [monitoring](monitoring.md) for the Slack verification procedure.

For a persistence check, record `model_version` from `/ready`, run `docker compose down` and then `docker compose up -d`, wait for health and verify the version is unchanged. Preserve named volumes during assessed replay. With the default evidence path, export model evidence from a running stack with `docker compose cp api:/evidence/lifecycle evidence/compose-lifecycle`. Compose mounts the evidence volume at `EVIDENCE_PATH` when that setting is provided.

## CI and image
Every push/PR builds the image and runs the tests inside it; successful main pushes publish ghcr.io/<lowercase owner/repo>:sha-<full commit SHA> and latest. GitHub-provided GITHUB_TOKEN authenticates, not a repository secret. Registry package visibility is controlled by GitHub; if private the evaluator requires read access. The workflow is not proof of successful publication until a green run and package tag exist.

To avoid repeating a slow local dependency download after a successful image publication, set NVDA_APP_IMAGE in .env to the exact published tag, then docker compose pull api mlflow alert-config and docker compose up --no-build -d. If image access requires authentication, use your own authorized GitHub registry login without committing credentials. The mandatory docker compose up --build -d path remains supported.

## Evidence status
GitHub Actions run `47493122157` passed 74 tests, including MLflow integration and local replay, brought up the full stack, verified that the serving model survived an API restart, and queried every provisioned dashboard panel. Prometheus fired an API outage alert and Alertmanager received it using the local route. The run published a commit-tagged GHCR image. See [the recorded CI output](../evidence/ci_monitoring.txt).

On 2026-12-05, the student pulled the published image and booted the full stack locally without rebuilding; `make test` passed 74 tests in 37.69 seconds and `make verify` confirmed API/MLflow health and model readiness. Actual Slack notification counters increased from 2 to 3 with zero failed notifications, and Slack showed firing and resolved notifications. See [local tests](../evidence/final_local_tests.txt), [local deployment](../evidence/final_local_deployment.txt), [Slack output](../evidence/monitoring_slack.txt) and [Slack screenshot](../evidence/slack_notification.png). The repository was renamed to `rayyme6/nvda-23i0531`; new CI publications use `ghcr.io/rayyme6/nvda-23i0531`. Historical image references are retained as evidence. Publication under the new name must be confirmed by the new workflow.
