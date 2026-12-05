# Individualized engineering challenge — 23i0531

## Scope

The student reports that the instructor clarified during the lab that the lab itself is the individualized challenge; no separate exercise prompt was assigned. The response below documents diagnosis and verification against this student's own implementation. It is not presented as a separate instructor-issued question.

## Engineering response

The challenge was to deliver an unattended, reproducible NVDA next-session probability service with auditable data and model versions, resilient central submission, and monitored adaptation. The implementation uses a CPU-friendly random forest, chronological evaluation with boundary purging, DVC snapshots, genuine MLflow runs, FastAPI, Docker Compose, GitHub Actions, persistent replay outboxes and Prometheus/Grafana/Alertmanager.

## Diagnosis and verification

| Issue encountered | Engineering response | Observed verification |
|---|---|---|
| Python 3.10 could not install the original NumPy pin. | Pin compatible versions and preserve the existing environment (179a705). | [ML test evidence](evidence/ml_tests.txt), [decision log](DECISIONS.md). |
| First CI image push returned a registry denial. | Added OCI repository source label and a Compose startup/persistence test (5378c93). | [Initial failure](evidence/ci_first_run.txt), [successful retry](evidence/ci_success.txt). |
| Slow local dependency installation threatened the deadline. | Build and test remotely in GitHub Actions, then pull the exact versioned image for local deployment rather than downloading Python wheels again. | [Local deployment](evidence/final_local_deployment.txt); 74 tests passed in 37.69 seconds in [local container test log](evidence/final_local_tests.txt). |
| A prediction can be accepted even when the HTTP response is lost. | Persist exact payload before POST; retry identical bytes across restarts and recover original receipt. | [Mock replay receipts](evidence/mock_replay/README.md), including receipt recovery and invalid input abstention. |
| Distribution changes can make a serving model unreliable; a new model is not necessarily better. | Freeze fitted PSI reference, detect matured Brier degradation, queue training and retain incumbent if candidate fails quality gate. | [Measured shift and actual MLflow promotion/rejection tests](evidence/mock_replay/ci_adaptation.txt). |
| Monitoring configuration alone does not demonstrate alert delivery. | Trigger a real offline API outage, verify Alertmanager and Slack delivery, then restore API. | [Notification counters and recovery](evidence/monitoring_slack.txt), [Slack firing/resolved screenshot](evidence/slack_notification.png). |

## Reproducibility and limitations

A [fresh checkout](evidence/fresh_checkout.txt) restored both DVC snapshots and reloaded the selected model. The [model manifest](evidence/lifecycle/model_manifest.json) identifies the artifact hash, training cutoff, data version, MLflow run and quality gate. [Local CI monitoring evidence](evidence/ci_monitoring.txt) records 74 passing tests, 14 dashboard queries and successful image publication. The final local deployment used a previously published image; CI independently exercised a fresh Docker build.

The actual instructor replay has not occurred. Mock receipts and controlled drift are development verification only; they do not establish private replay skill or instructor API compatibility. No private credentials or future labels were used. The final repository URL and commit SHA will be submitted through the designated channel.

See [PLAN.md](PLAN.md), [DECISIONS.md](DECISIONS.md), [README.md](README.md) and [submission.json](submission.json) for the complete engineering record.
