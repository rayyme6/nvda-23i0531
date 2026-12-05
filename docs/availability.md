# Seven-day availability

The student reports an additional verbal instruction to keep the deployment accessible for at least seven days. The written contract describes a public repository and outbound replay polling, and does not require a public inbound connection to a laptop. Confirm whether the instructor means repository/image access, live inspection API access, or both.

- Retain the public repository, submitted SHA, public/readable GHCR image, workflow evidence, and exported models.
- For seven-day live availability, use a persistent VM or approved always-on machine, not a GitHub-hosted CI runner. Compose services already use restart policies and persistent volumes. Run the exact submitted commit/image in offline mode until authorized replay configuration is supplied.
- Keep MLflow, Grafana, Prometheus, and Alertmanager bound to loopback; do not publish management services or webhook/token credentials. For remote inspection use an approved HTTPS reverse proxy, restricted network, or stable authenticated tunnel. If publicly exposing a demo, use only explicitly approved endpoints and keep operational replay evidence private.
- Do not run two replay agents for the same roll/session. Keep credentials in the private .env, preserve volumes, and switch only the authorized instance when instructed.
- Confirm the external URL from another network, record the response and date, keep the host powered and network available, and periodically check readiness. A temporary Kind cluster, image registry, or short-lived tunnel alone is not proof of seven-day uptime.

## Deployed inspection endpoint

Azure student verification was unsuccessful, so the student configured a laptop-based Tailscale Funnel rather than purchasing cloud infrastructure. Public HTTPS URL: https://rayyan-g551jw.tailadd8a7.ts.net. A Python allowlist proxy bound to 127.0.0.1:8088 forwards only GET /health, /ready and /prediction/preview (root maps to /health) to the local API. A systemd unit named nvda-public runs the proxy with automatic restart and DynamicUser. Docker, tailscaled and nvda-public were enabled for automatic startup. The Funnel was configured in background mode using `sudo tailscale funnel --bg 8088`.

The [recorded output](../evidence/public_deployment.txt) shows successful HTTPS health, readiness and historical inference on 2026-12-05 08:51:47 UTC. The student later reported all endpoints working; independent external probe results and seven-day continuous uptime have not yet been recorded. Keep the host plugged in, disable automatic suspend, retain network access, and preserve Docker volumes. Maintain availability through at least 2026-12-12 08:51:47 UTC, or the instructor's later specified date. Check the service from another network periodically. Do not expose management ports or private replay data. This is not independent cloud hosting or a guaranteed SLA.

The running Compose image is the previously verified version; subsequent repository changes were documentation and Kubernetes verification additions. No rebuild is needed merely to publish the documentation. For authorized replay, use the frozen source/image and only change private runtime configuration. The public preview intentionally becomes unavailable in replay mode; health and readiness remain inspectable.
