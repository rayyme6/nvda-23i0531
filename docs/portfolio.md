# Engineering case study — NVDA Market Intelligence

## Problem

Deliver a reproducible, self-operating probability forecasting API that can survive unreliable data and transport failures, detect degradation, and promote a better model without manual intervention. The project was built as a four-hour individual MLOps assessment with unrestricted AI assistance and verified execution.

## Engineering decisions

**Data and modeling.** Two DVC snapshots and canonical hashes make the input version reproducible. Ten causal features and chronological split purging protect against lookahead. Random forest won validation Brier selection; historical holdout skill was marginal (0.061% relative Brier skill), so the work emphasizes operational reliability rather than claiming an exploitable trading signal.

**Reliable orchestration.** The replay agent stores an exact payload before transmission and recovers accepted receipts on idempotent retry. Separate evidence delivery keeps operational reporting off the prediction-critical path. The implementation uses a deterministic decision policy rather than an unnecessary external LLM dependency.

**Model adaptation.** Frozen quantile reference profiles and matured Brier excess trigger background training; the candidate is evaluated against both baseline and incumbent, then deployed atomically only on a passing gate. Insufficient labels block training without dropping the request.

**Delivery and observability.** Docker Compose packages the complete stack. CI builds and tests the image, verifies persistence and publishes immutable SHA tags. Prometheus and Grafana expose actual service metrics; Alertmanager sent real Slack firing and resolved messages. Offline Kubernetes scaled from one to three replicas and back while preserving a common model.

## Measured outcomes

- 74 automated tests passed locally and in CI.
- Two reproducible DVC snapshots and two verified MLflow runs with reloadable artifacts.
- 14 Grafana queries verified against Prometheus; actual Slack delivery with zero failed notifications during the recorded check.
- Kubernetes: 3 ready replicas, successful concurrent service requests and identical active model after restart.
- Public HTTPS inspection verified from the student's deployment; seven-day availability depends on the host.

## Lessons and limitations

The first registry publication failed despite successful tests. The OCI source label and retry resolved publication, and the actual failure was retained. A later Kubernetes test initially targeted a terminating pod; filtering ready non-terminating pods fixed the verification race. Remote CI avoided slow local downloads. Private instructor replay remains a separate evaluation, and the offline scaling demonstration is not a multi-writer replay architecture.

See [verified evidence](../evidence/README.md) and [engineering decisions](../DECISIONS.md).
