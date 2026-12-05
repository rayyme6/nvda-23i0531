# Monitoring and adaptation

Prometheus scrapes real counters/gauges; Grafana provisions NVDA Operations with 14 panels including distribution PSI, matured Brier, backlog and lifecycle. PSI uses fitted feature quantile cuts and counts in each model manifest, with a 0.5 pseudocount. Reference minimum 120, recent independent window 30, PSI >=0.25 in >=2 of 4 monitored features. A 20-outcome window for the active model flags mean Brier excess >=0.05 against its original causal baseline. These are fixed engineering thresholds intended to limit noise and avoid immediate retraining on isolated shifts; small samples and short replay may limit detection. NaN in metrics means not measured, not zero. Existing legacy models without fitted profile fall back to historical cutoff. New models preserve fitted reference regardless of later repairs.

A new drift signal enqueues retraining, with blocked requests retained until new data, and repeated active alerts coalesced. Worker uses exact validated visible history, actual MLflow, same validation dates for candidate and incumbent, and atomically promotes only passing artifacts. Prediction continues independently. The integration tests exercise distribution shift, performance trigger, blocked/resumed training, real tracked passing and failing candidates, serving reload and central evidence against a mock server. Test fixtures are deliberately synthetic where marked, not actual replay.

## Actual monitoring verification
Use only offline mode. Ensure the approved Slack channel has an incoming webhook, set SLACK_WEBHOOK_URL in private .env (and optionally SLACK_CHANNEL), never commit it. For an existing stack, regenerate and recreate the receiver:

    docker compose run --rm alert-config
    docker compose up -d --force-recreate alertmanager

Start the complete stack, then run:

    python -m scripts.verify_monitoring --slack | tee evidence/monitoring_slack.txt

If Grafana password differs from admin, export GRAFANA_ADMIN_PASSWORD in the shell privately before running. The script verifies every dashboard PromQL query against actual Prometheus data, stops only the offline API to trigger the genuine NVDAAPIUnavailable alert, verifies Alertmanager received it and Slack notification counters advanced, then restarts the API in a finally block. Do not run in graded replay. Save a redacted screenshot of the matching Slack alert in evidence/; never expose webhook or credentials. With no webhook, run without --slack to test the local route only. CI runs the local route with no secrets and does not claim Slack delivery. If interrupted manually, restore service with docker compose start api.

Reference: Prometheus Alertmanager configuration docs https://prometheus.io/docs/alerting/latest/configuration/.
