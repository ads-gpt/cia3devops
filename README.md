# CIA 3 – Deploy and Manage a Web Application Using Kubernetes (CO3)

A small Python/Flask web app deployed on Kubernetes with a Deployment, a Service, a ConfigMap, a Secret, a Job and a CronJob, plus a deliberately broken manifest for the troubleshooting task.

Image: `ghcr.io/ads-gpt/cia3devops:v1`. GitHub Actions builds and pushes it on every push to `main` (`.github/workflows/docker-publish.yml`).

## Repository layout

```
app/
  app.py              Flask web app (/, /health, /ready, /api/info)
  tasks.py            one-off tasks used by the Job and CronJob
  templates/index.html
  requirements.txt
Dockerfile            python:3.12-slim + gunicorn, runs as non-root, port 8080
k8s/
  00-namespace.yaml   namespace cia3
  01-deployment.yaml  Task 1
  02-service.yaml     Task 2  (NodePort 30080)
  03-configmap.yaml   Task 3
  04-secret.yaml      Task 4
  05-job.yaml         Task 5
  06-cronjob.yaml     Task 6
  07-broken-deployment.yaml  Task 7 (3 deliberate bugs)
```

## App endpoints

| Path | Purpose |
|---|---|
| `/` | HTML page: serving pod, ConfigMap values, masked Secret values |
| `/health` | liveness probe |
| `/ready` | readiness probe |
| `/api/info` | the same data as JSON |

---

## Running on Killercoda

Open <https://killercoda.com/playgrounds/scenario/kubernetes>. This gives you a `controlplane` node and a `node01` worker, with `kubectl` ready to use.

### Step 0 – Get the code

```bash
git clone https://github.com/ads-gpt/cia3devops.git
cd cia3devops
kubectl get nodes
kubectl apply -f k8s/00-namespace.yaml
kubectl config set-context --current --namespace=cia3   # later commands can skip -n cia3
```

### Task 1 – Deployment

```bash
kubectl apply -f k8s/01-deployment.yaml
kubectl rollout status deployment/webapp
kubectl get deploy,rs,pods -o wide
kubectl describe deployment webapp
kubectl logs deploy/webapp
```
Expected: 2 pods `Running`, `READY 1/1`. The log line `WARNING: secret value(s) not set` is expected until Task 4.

### Task 2 – Service

```bash
kubectl apply -f k8s/02-service.yaml
kubectl get svc,endpoints
kubectl describe svc webapp-svc

# From the node (NodePort):
curl -s http://localhost:30080/health
curl -s http://localhost:30080/api/info

# From inside the cluster (Service DNS):
kubectl run tmp --rm -it --image=busybox:1.36 --restart=Never -- wget -qO- http://webapp-svc/api/info
```
**Browser:** in Killercoda, open the menu (top right) → **Traffic / Ports**, enter **30080** and click **Access**. Refresh a few times: the "Pod name" changes because the Service load-balances across pods.

### Task 3 – ConfigMap

```bash
kubectl apply -f k8s/03-configmap.yaml
kubectl get configmap webapp-config -o yaml
kubectl rollout restart deployment/webapp
kubectl rollout status deployment/webapp
kubectl exec deploy/webapp -- printenv APP_ENV APP_VERSION APP_MESSAGE APP_COLOR
curl -s http://localhost:30080/api/info
```
Refresh the browser: the header is now blue and shows the ConfigMap message.

### Task 4 – Secret

```bash
kubectl apply -f k8s/04-secret.yaml
# (CLI alternative: kubectl create secret generic webapp-secret --from-literal=DB_USER=admin --from-literal=DB_PASSWORD=S3cureP@ss123 --from-literal=API_KEY=demo-api-key-abc123)
kubectl get secret webapp-secret
kubectl describe secret webapp-secret                  # values hidden, sizes only
kubectl get secret webapp-secret -o jsonpath='{.data.DB_PASSWORD}' | base64 -d; echo

kubectl rollout restart deployment/webapp
kubectl rollout status deployment/webapp
kubectl logs deploy/webapp | grep "Config check"      # "Config check OK: secrets loaded"
kubectl exec deploy/webapp -- printenv DB_USER DB_PASSWORD
kubectl exec deploy/webapp -- ls /etc/webapp-secret
kubectl exec deploy/webapp -- cat /etc/webapp-secret/API_KEY; echo
```
The web page now shows the Secret values (masked) and the mounted secret files.

### Task 5 – Job

```bash
kubectl apply -f k8s/05-job.yaml
kubectl wait --for=condition=complete job/webapp-init-job --timeout=180s
kubectl get jobs
kubectl get pods -l job-name=webapp-init-job
kubectl logs job/webapp-init-job
kubectl describe job webapp-init-job
```
Expected: `COMPLETIONS 1/1`, pod `Completed`, and logs ending with `Job completed successfully`.

### Task 6 – CronJob

```bash
kubectl apply -f k8s/06-cronjob.yaml
kubectl get cronjob
kubectl get jobs --watch            # wait about 2–3 minutes, then Ctrl+C
kubectl get pods
kubectl logs job/$(kubectl get jobs -o name | grep healthcheck | tail -1 | cut -d/ -f2)
kubectl describe cronjob webapp-healthcheck

# Optional – run it right now instead of waiting:
kubectl create job manual-check --from=cronjob/webapp-healthcheck
kubectl logs job/manual-check
```
Expected: a new job every minute, and logs with `{"status":"UP"}` and `STATUS: UP`.

### Task 7 – Troubleshooting

**Break the app**
A rolling update would keep the healthy old pods running, so delete the Deployment first to get a real outage:
```bash
kubectl delete deployment webapp
kubectl apply -f k8s/07-broken-deployment.yaml
kubectl get pods                    # ErrImagePull / ImagePullBackOff
kubectl get endpoints webapp-svc    # no endpoints
curl -s -m 5 http://localhost:30080/health || echo "APP DOWN"
```

**Problem 1: bad image tag**
```bash
kubectl describe pod -l app=webapp | grep -A10 Events     # "ghcr.io/ads-gpt/cia3devops:v9: not found"
kubectl get events --sort-by=.lastTimestamp | tail -15
kubectl set image deployment/webapp webapp=ghcr.io/ads-gpt/cia3devops:v1
kubectl get pods                                          # now CreateContainerConfigError
```

**Problem 2: wrong Secret name**
```bash
kubectl describe pod -l app=webapp | grep -A10 Events     # secret "webapp-secrets" not found
kubectl get secrets                                       # the real name is webapp-secret
kubectl patch deployment webapp --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/envFrom/1/secretRef/name","value":"webapp-secret"}]'
kubectl get pods                                          # Running but READY 0/1, restarts increasing
```

**Problem 3: wrong probe port**
```bash
kubectl describe pod -l app=webapp | grep -iE "probe|Unhealthy"   # connection refused on :5000
kubectl get endpoints webapp-svc                                   # empty, so no ready pods
```

**Restore (re-apply the known-good manifest)**
```bash
kubectl apply -f k8s/01-deployment.yaml
kubectl rollout status deployment/webapp
kubectl get pods,endpoints
kubectl rollout history deployment/webapp
curl -s http://localhost:30080/health
```
The CronJob history and logs from this period show `STATUS: DOWN` followed by `STATUS: UP`, which is good evidence of the outage and the recovery.

### Task 8 – Demo

```bash
kubectl get all,configmap,secret -n cia3 -o wide
kubectl scale deployment webapp --replicas=3 && kubectl get pods -o wide
kubectl delete pod $(kubectl get pods -l app=webapp -o name | head -1 | cut -d/ -f2) && kubectl get pods -w   # self-healing
for i in 1 2 3 4 5 6; do curl -s http://localhost:30080/api/info | grep -o '"pod":"[^"]*"'; done              # load balancing
```

### Cleanup

```bash
kubectl delete namespace cia3
```

---

## Explanation of the Kubernetes resources

| Resource | Why it is used |
|---|---|
| **Namespace** `cia3` | Keeps all assignment resources together; deleting it cleans everything up. |
| **Deployment** `webapp` | Declares the desired state: 2 replicas of the app image. It manages a ReplicaSet, which keeps the pods running (self-healing) and does zero-downtime rolling updates (`maxUnavailable: 0`). |
| **Pods** | Run the gunicorn/Flask container on port 8080 as a non-root user, with CPU and memory requests and limits. |
| **Probes** | `readinessProbe` (`/ready`) decides whether a pod receives traffic; `livenessProbe` (`/health`) restarts a container that stops responding. |
| **Service** `webapp-svc` (NodePort) | A stable virtual IP and DNS name (`webapp-svc`) that load-balances across ready pods by the label `app: webapp`. It maps port 80 to container port 8080 and exposes it on every node at port 30080. |
| **ConfigMap** `webapp-config` | Non-sensitive settings (env, version, message, colour) kept out of the image and injected as env vars with `envFrom`. |
| **Secret** `webapp-secret` | Credentials, stored base64-encoded and hidden in `describe`. They are injected as env vars **and** mounted read-only as files under `/etc/webapp-secret`. |
| **Job** `webapp-init-job` | Runs `tasks.py init` once until it succeeds (`backoffLimit: 3`, `restartPolicy: Never`). |
| **CronJob** `webapp-healthcheck` | Creates a Job every minute (`*/1 * * * *`) that calls the Service's `/health` endpoint. `concurrencyPolicy: Forbid` stops runs from overlapping, and history limits keep the cluster tidy. |

### Troubleshooting summary (Task 7)

| Symptom | Diagnosis command | Root cause | Fix |
|---|---|---|---|
| `ImagePullBackOff` | `kubectl describe pod` → Events | image tag `v9` does not exist | `kubectl set image ... :v1` |
| `CreateContainerConfigError` | `kubectl describe pod` → Events | Secret name typo `webapp-secrets` | patch the name to `webapp-secret` |
| `READY 0/1`, restarts, empty endpoints | `kubectl describe pod`, `kubectl get endpoints` | probes on port 5000, but the app listens on 8080 | re-apply `01-deployment.yaml` |

---

# CIA 3 Mini Project: TaskBoard (end-to-end CI/CD + Kubernetes + Monitoring)

**TaskBoard** is a Kanban task tracker (Flask + PostgreSQL) used to demonstrate a complete DevOps workflow:

```
 VS Code  ──git push──►  GitHub Actions (CI)  ──image──►  GHCR
                          lint · tests · build · smoke test · Trivy scan
                          └─ commits new image tag to deploy/k8s/kustomization.yaml
                                             │
                     Argo CD (GitOps CD) ◄───┘ watches the repo, syncs automatically
                                             │
                     Kubernetes (kind): Deployment + HPA + Service + PostgreSQL StatefulSet
                                             │
        Prometheus (ServiceMonitor + alert rules) ─► Alertmanager ─► alert receiver
        Grafana dashboard (provisioned from Git)
```

## Layout

```
taskboard/                      the application
  app/                          Flask app: UI, REST API, /health, /ready, /metrics
  tests/                        pytest unit tests (17 tests, ~94% coverage)
  Dockerfile                    multi-stage, non-root image
.github/workflows/taskboard-ci-cd.yml   CI/CD pipeline
deploy/kind/cluster.yaml        2-node Kubernetes cluster
deploy/k8s/                     everything Argo CD deploys (Kustomize)
  deployment.yaml service.yaml hpa.yaml postgres.yaml configmap.yaml
  monitoring.yaml               ServiceMonitor + PrometheusRule (6 alerts)
  dashboards/taskboard.json     Grafana dashboard
deploy/argocd/taskboard-app.yaml       Argo CD Application (auto-sync, self-heal, prune)
deploy/monitoring/values.yaml   kube-prometheus-stack Helm values (Alertmanager routing)
deploy/monitoring/alert-receiver.yaml  webhook that logs alert notifications
scripts/loadgen.sh              traffic generator
```

## Bootstrap (once)

```bash
kind create cluster --config deploy/kind/cluster.yaml
helm install metrics-server metrics-server/metrics-server -n kube-system --set 'args={--kubelet-insecure-tls}'
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace -f deploy/monitoring/values.yaml
kubectl apply -f deploy/monitoring/alert-receiver.yaml
kubectl create namespace argocd
kubectl apply -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl create namespace taskboard
kubectl -n taskboard create secret generic taskboard-db --from-literal=password="$(openssl rand -hex 16)"
kubectl apply -f deploy/argocd/taskboard-app.yaml
```

After that, every `git push` that changes `taskboard/` is tested, built, pushed and rolled out automatically.

| URL (via SSH tunnel) | Service |
|---|---|
| http://localhost:30080 | TaskBoard |
| http://localhost:30300 | Grafana (admin / admin123) |
| http://localhost:30090 | Prometheus |
| http://localhost:30093 | Alertmanager |
| https://localhost:30443 | Argo CD |
