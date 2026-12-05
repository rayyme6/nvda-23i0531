#!/usr/bin/env bash
set -euo pipefail
NS=nvda-bonus
K=(kubectl -n "$NS")
api_pods() {
  "${K[@]}" get pods -l app=nvda-api -o json | python -c 'import json,sys; print("\n".join(p["metadata"]["name"] for p in json.load(sys.stdin)["items"] if not p["metadata"].get("deletionTimestamp") and any(c["type"]=="Ready" and c["status"]=="True" for c in p["status"].get("conditions",[]))))'
}
verify() {
  local expected="$1"
  "${K[@]}" rollout status deployment/nvda-api --timeout=300s
  "${K[@]}" get deployment,pods,svc,pvc -o wide
  local ready
  ready=$("${K[@]}" get deploy nvda-api -o jsonpath='{.status.readyReplicas}')
  test "$ready" = "$expected"
  local endpoints
  for i in $(seq 1 30); do
    endpoints=$("${K[@]}" get endpointslice -l kubernetes.io/service-name=nvda-api -o json | python -c 'import json,sys; print(sum(1 for item in json.load(sys.stdin)["items"] for ep in item["endpoints"] if ep["conditions"].get("ready") is True))')
    if [ "$endpoints" = "$expected" ]; then break; fi
    sleep 2
  done
  test "$endpoints" = "$expected"
  echo "READY_REPLICAS=$ready SERVICE_READY_ENDPOINTS=$endpoints"
  local pod
  for pod in $(api_pods); do
    "${K[@]}" exec "$pod" -c api -- python -c 'import json,urllib.request,os; get=lambda p:json.load(urllib.request.urlopen("http://127.0.0.1:8000"+p,timeout=10)); h=get("/health"); r=get("/ready"); p=get("/prediction/preview"); assert h=={"status":"ok","roll_no":"23i0531"} and r["ready"] and p["model_version"]==r["model_version"] and 0<=p["probability_up"]<=1; assert os.environ["DATA_MODE"]=="offline"; print(json.dumps({"pod":os.environ["HOSTNAME"],"health":h,"ready":r,"preview":p}))'
  done
  pod=$(api_pods | head -n 1)
  "${K[@]}" exec "$pod" -c api -- python -c 'import concurrent.futures,json,urllib.request; get=lambda _:json.load(urllib.request.urlopen("http://nvda-api:8000/ready",timeout=15)); pool=concurrent.futures.ThreadPoolExecutor(max_workers=4); rows=list(pool.map(get,range(12))); assert all(x["ready"] for x in rows); assert len({x["model_version"] for x in rows})==1; print("SERVICE_REQUESTS=12 SUCCESS=12 VERSION="+rows[0]["model_version"])'
}
kubectl apply -f k8s/offline.yaml
"${K[@]}" rollout status deployment/mlflow --timeout=300s
verify 1
before=$("${K[@]}" exec "$(api_pods | head -n 1)" -c api -- python -c 'import json; print(json.load(open("/evidence/lifecycle/model_manifest.json"))["model_version"])')
"${K[@]}" scale deployment/nvda-api --replicas=3
verify 3
for pod in $(api_pods); do
  after=$("${K[@]}" exec "$pod" -c api -- python -c 'import json; print(json.load(open("/evidence/lifecycle/model_manifest.json"))["model_version"])')
  test "$before" = "$after"
done
echo "SCALE_1_TO_3_VERIFIED shared_model=$before"
"${K[@]}" scale deployment/nvda-api --replicas=1
"${K[@]}" rollout status deployment/nvda-api --timeout=300s
"${K[@]}" rollout restart deployment/nvda-api
verify 1
after=$("${K[@]}" exec "$(api_pods | head -n 1)" -c api -- python -c 'import json; print(json.load(open("/evidence/lifecycle/model_manifest.json"))["model_version"])')
test "$before" = "$after"
echo "PERSISTENCE_VERIFIED shared_model=$after"
