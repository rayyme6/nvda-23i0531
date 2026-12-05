# Optional Kubernetes bonus

The mandatory, locally verified Compose deployment is unchanged. The bonus runs the actual application and MLflow on a disposable single-node Kind cluster, in **offline mode only**. It uses Kubernetes Deployments, ClusterIP Services, PVCs, health/readiness/startup probes, and internal service discovery. Both data and model provenance use the normal application code. API replicas share one persistent model directory on one node, with the existing filesystem lock preventing duplicate bootstrap training. This is a single-node scaling demonstration, not a multi-node HA guarantee.

To reproduce on a host with Docker, Kind v0.27.0 and kubectl v1.32.2:

    docker build -t nvda-app:bonus .
    kind create cluster --name nvda-bonus --image kindest/node:v1.32.2@sha256:f226345927d7e348497136874b6d207e0b32cc52154ad8323129352923a3142f
    kind load docker-image nvda-app:bonus --name nvda-bonus
    bash scripts/verify_kubernetes.sh

The script verifies one ready pod and Service endpoint, scales to three ready pods and endpoints, checks real health/readiness/preview in each pod and twelve concurrent Service requests, confirms the common model version, scales back and restarts the deployment to verify persistence. Workflow logs and downloadable diagnostics are actual evidence only when the run succeeds. No central requests or Slack credentials are used in this cluster.

**Do not scale the replay agent:** it uses local SQLite state and has no distributed leader election. Keep the verified Compose stack as the single active replay deployment. The bonus cluster does not include the monitoring stack, which is separately implemented and verified in Compose. CI deletes the cluster after the test; it is not public hosting or seven-day availability.

## Executed evidence
[Successful GitHub Actions run 47498950200](https://github.com/rayyme6/nvda-23i0531/actions/runs/47498950200) verified all stages. See [captured execution log](../evidence/kubernetes_ci.txt). The first run failed during pod restart verification; the corrected script excludes terminating/unready pods. The CI cluster was deleted after completion.
