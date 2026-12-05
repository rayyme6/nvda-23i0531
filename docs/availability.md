# Seven-day availability

The student reports an additional verbal instruction to keep the deployment accessible for at least seven days. The written contract describes a public repository and outbound replay polling, and does not require a public inbound connection to a laptop. Confirm whether the instructor means repository/image access, live inspection API access, or both.

- Retain the public repository, submitted SHA, public/readable GHCR image, workflow evidence, and exported models.
- For seven-day live availability, use a persistent VM or approved always-on machine, not a GitHub-hosted CI runner. Compose services already use restart policies and persistent volumes. Run the exact submitted commit/image in offline mode until authorized replay configuration is supplied.
- Keep MLflow, Grafana, Prometheus, and Alertmanager bound to loopback; do not publish management services or webhook/token credentials. For remote inspection use an approved HTTPS reverse proxy, restricted network, or stable authenticated tunnel. If publicly exposing a demo, use only explicitly approved endpoints and keep operational replay evidence private.
- Do not run two replay agents for the same roll/session. Keep credentials in the private .env, preserve volumes, and switch only the authorized instance when instructed.
- Confirm the external URL from another network, record the response and date, keep the host powered and network available, and periodically check readiness. A temporary Kind cluster, image registry, or short-lived tunnel alone is not proof of seven-day uptime.

No public live endpoint or seven-day uptime is claimed as of the development verification. Cloud hosting requires an approved account/host and possibly payment; do not expose services or purchase infrastructure without the student's authorization.
