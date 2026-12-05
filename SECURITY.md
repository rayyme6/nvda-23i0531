# Security

This academic simulation is not a production financial service. Do not report secrets in public issues or commit them to Git.

- Keep `.env`, market API tokens and Slack webhooks private. Rotate any exposed credentials.
- Keep MLflow, Grafana, Prometheus and Alertmanager on localhost or a restricted network. The public demo intentionally exposes only allowlisted inspection GET endpoints.
- Use offline mode for development; connect to the instructor replay API only when authorized.
- Do not deploy multiple replay writers for the same roll/session, or load untrusted joblib artifacts.
- If you discover a security concern, contact the repository owner privately through an established channel; avoid including exploitable details or sensitive data in public reports.

See [deployment](docs/deployment.md) and [availability](docs/availability.md) for the configuration boundaries.
