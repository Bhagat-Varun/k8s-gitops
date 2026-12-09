# k8s-gitops-demo

A local GitOps lab: a tiny Python HTTP API in Docker, a two-node `kind` Kubernetes cluster, Traefik ingress, Argo CD continuous delivery, and Prometheus/Grafana monitoring — all running on Windows with WSL2.

- GitHub: https://github.com/Bhagat-Varun/k8s-gitops-demo
- Docker Hub images: `varungucpc007/demo-app:v1`, `varungucpc007/demo-app:v2`, `varungucpc007/demo-app:v3`
- App URL: http://demo.localhost/ (via host port 80)
- Argo CD UI: http://localhost:8080 after port-forward
- Grafana: http://localhost:3000 after port-forward

## Architecture

```mermaid
flowchart TB
  subgraph Windows["Windows host"]
    Browser["Browser<br/>demo.localhost / Argo CD / Grafana"]
    DD["Docker Desktop 4.102.0<br/>WSL2 integration"]
  end

  subgraph WSL["WSL2 Ubuntu"]
    CLI["git · kubectl v1.36.1<br/>kind v0.33.0 · Helm v4.3.3"]
    Repo["~/k8s-gitops-demo<br/>(this repository)"]
  end

  subgraph External["External services"]
    GH["GitHub repo<br/>k8s-gitops-demo (main)"]
    DH["Docker Hub<br/>varungucpc007/demo-app"]
  end

  subgraph Cluster["kind cluster: gitops-demo"]
    AC["Argo CD v3.6.4<br/>automated sync + prune + selfHeal"]
    Traefik["Traefik v3.8.0<br/>NodePort 30080/30443"]
    App["demo-app Deployment<br/>3 replicas · non-root · probes"]
    Mon["Prometheus + kube-state-metrics<br/>Grafana 13.3.2"]
  end

  CLI --> Repo
  Repo -->|git push| GH
  CLI -->|docker build/push| DH
  GH -->|watches k8s/| AC
  AC -->|applies manifests| App
  DH -->|pulls image| App
  App --> Traefik
  Traefik -->|host 80/443| Browser
  App --> Mon
  Mon --> Browser
  DD --> CLI
```

## Tools and pinned versions

| Tool | Version | Purpose |
|---|---|---|
| WSL2 Ubuntu | WSL 2 | Linux runtime on Windows |
| Docker Desktop | 4.102.0.247973 (Engine 29.10.1) | Container runtime, WSL integration |
| git | 2.53.0 | Source control |
| kubectl | v1.36.1 | Cluster client (cluster nodes run v1.37.0) |
| kind | v0.33.0 | Local Kubernetes clusters in Docker |
| kind node image | `kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5` | Pinned cluster nodes |
| Helm | v4.3.3 | Chart package manager |
| Python base image | `python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604` | Pinned app base image |
| Traefik chart | 43.1.0 (image v3.8.0) | Ingress controller (not ingress-nginx) |
| Argo CD | v3.6.4 | GitOps controller |
| kube-prometheus-stack | 94.5.0 | Prometheus + Grafana + kube-state-metrics |

## Repository layout

```
.
├── app/
│   ├── app.py                       # Live status page (/), /stats JSON, /health probe
│   └── Dockerfile                   # pinned base image, non-root UID 10001
├── argocd/
│   ├── application.yaml             # Argo CD Application → k8s/ (automated, prune, selfHeal)
│   └── health-checks-patch.json     # custom health checks for kind NodePort Ingress
├── k8s/
│   ├── deployment.yaml              # 3 replicas, probes, requests/limits
│   ├── service.yaml                 # ClusterIP :80 → :8000
│   └── ingress.yaml                 # demo.localhost → demo-app:80
├── monitoring/
│   ├── values.yaml                  # low-resource kube-prometheus-stack values
│   └── demo-app-pods-dashboard.json # Grafana dashboard for demo-app pods
├── screenshots/                     # real UI captures (Argo CD, Grafana, app)
├── kind-config.yaml                 # 2 nodes, host 80→30080 and 443→30443
└── traefik-values.yaml               # NodePort values for Traefik
```

## Run steps (WSL2 terminal unless marked otherwise)

### 1. Prerequisites

Install Docker Desktop on Windows with WSL integration enabled, then in WSL install pinned `kubectl`, `kind` and `helm`, and confirm:

```bash
docker --version
git --version
kubectl version --client
kind version
helm version --short
docker run --rm alpine:3.22 echo DOCKER_WSL_INTEGRATION_OK
```

### 2. Build and push the image

Replace `varungucpc007` with your own Docker Hub username if you fork this repo.

```bash
cd ~/k8s-gitops-demo/app
docker build -t varungucpc007/demo-app:v1 .
docker run -d --name demo-app-test -p 8000:8000 varungucpc007/demo-app:v1
curl -sS http://127.0.0.1:8000/health
docker rm -f demo-app-test
docker login
docker push varungucpc007/demo-app:v1
```

### 3. Create the cluster

```bash
cd ~/k8s-gitops-demo
kind create cluster --config kind-config.yaml --wait 180s
kubectl get nodes -o wide
```

### 4. Install Traefik

```bash
helm repo add traefik https://traefik.github.io/charts
helm repo update traefik
helm upgrade --install traefik traefik/traefik \
  --version 43.1.0 \
  --namespace traefik --create-namespace \
  -f traefik-values.yaml --wait --timeout 5m
kubectl apply -f k8s/ingress.yaml
curl -sS -H 'Host: demo.localhost' http://127.0.0.1/health
```

### 5. Install Argo CD and hand control to Git

```bash
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.4/manifests/install.yaml
kubectl wait --for=condition=Ready pod --all -n argocd --timeout=300s
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 -d > ~/.argocd-admin-password
chmod 600 ~/.argocd-admin-password
kubectl patch configmap argocd-cm -n argocd --type merge \
  --patch-file argocd/health-checks-patch.json
kubectl apply -f argocd/application.yaml
kubectl get application demo-app -n argocd -o wide
```

Open the UI with:

```bash
kubectl port-forward svc/argocd-server -n argocd 8080:80 --address 127.0.0.1
```

Browser: http://localhost:8080 — user `admin`, password from `cat ~/.argocd-admin-password` (run in your own terminal; never commit it).

### 6. Install monitoring

```bash
helm upgrade --install monitoring \
  oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack \
  --version 94.5.0 \
  --namespace monitoring --create-namespace \
  -f monitoring/values.yaml --wait --timeout 12m
kubectl wait --for=condition=Ready pod --all -n monitoring --timeout=300s
kubectl create configmap grafana-dashboard-demo-app-pods -n monitoring \
  --from-file=dashboard.json=monitoring/demo-app-pods-dashboard.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl label configmap grafana-dashboard-demo-app-pods -n monitoring \
  grafana_dashboard=1 --overwrite
kubectl get secret monitoring-grafana -n monitoring \
  -o jsonpath='{.data.admin-password}' | base64 -d > ~/.grafana-admin-password
chmod 600 ~/.grafana-admin-password
kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80 --address 127.0.0.1
```

Browser: http://localhost:3000 — user `admin`, password from `cat ~/.grafana-admin-password`. Open **Demo App - Kubernetes Pods**.

## GitOps proofs already demonstrated

| Proof | Command / action | Result |
|---|---|---|
| Git → cluster | `replicas: 2` → `3` in `k8s/deployment.yaml`, commit `81e23ae`, push | Argo CD applied 3 replicas (~3 min poll) |
| selfHeal | `kubectl scale deployment demo-app --replicas=1` | Restored to 3 from Git |
| Release | built/pushed `v2`, commit `591424c` changed image tag | Rolling update to v2 |
| Rollback | `git revert 591424c` → commit `6a5fdb1` | Rolled back to v1 |
| Live UI release | built/pushed `v3`, commit `30cd924`, added Downward API env | Animated status page with live pod stats |

Useful checks:

```bash
kubectl get application demo-app -n argocd -o wide
kubectl get deployment demo-app -o jsonpath='{.spec.replicas}'
curl -sS -H 'Host: demo.localhost' http://127.0.0.1/
git log --oneline -6
```

## Screenshots

Captured from the live `gitops-demo` cluster (browser sessions against Argo CD, Grafana and the Traefik ingress). Every image below is a real capture, not a mockup.

| What it proves | Image |
|---|---|
| Argo CD — `demo-app` is **Synced** to `main` and **Healthy** | [08-argocd-synced-healthy.png](screenshots/08-argocd-synced-healthy.png) |
| Argo CD — application tree with all resources healthy | [08-argocd-app-details.png](screenshots/08-argocd-app-details.png) |
| Grafana — "Demo App - Kubernetes Pods" dashboard with live metrics | [11-grafana-pods.png](screenshots/11-grafana-pods.png) |
| App — live v3 status page at `http://demo.localhost/` | [13-live-page.png](screenshots/13-live-page.png) |

![Argo CD showing demo-app Synced and Healthy](screenshots/08-argocd-synced-healthy.png)

*Argo CD: the GitOps application is Synced and Healthy.*

![Argo CD application details tree](screenshots/08-argocd-app-details.png)

*Argo CD: Service, Deployment, Ingress, ReplicaSets and pods are all healthy.*

![Grafana Demo App - Kubernetes Pods dashboard](screenshots/11-grafana-pods.png)

*Grafana: pod inventory and ready-pod count from Prometheus + kube-state-metrics.*

![Live demo-app status page](screenshots/13-live-page.png)

*The app page served through Traefik, showing live pod, node and request data.*

## Cleanup

WSL2 terminal:

```bash
cd ~/k8s-gitops-demo
kubectl delete -f argocd/application.yaml
helm uninstall monitoring -n monitoring
helm uninstall traefik -n traefik
kubectl delete namespace monitoring traefik argocd
kind delete cluster --name gitops-demo
docker rm -f demo-app-test
docker rmi varungucpc007/demo-app:v1 varungucpc007/demo-app:v2 demo-app:v1
rm -f ~/.argocd-admin-password ~/.grafana-admin-password
```

Windows PowerShell (optional, shuts down the WSL VM):

```powershell
wsl --shutdown
```

## Notes and lessons

- No webhook is configured, so Argo CD notices Git changes on its ~3-minute poll. Force a demo refresh with:
  `kubectl patch application demo-app -n argocd --type merge -p '{"metadata":{"annotations":{"argocd.argoproj.io/refresh":"hard"}}}'`
- `argocd/health-checks-patch.json` overrides Argo CD's Ingress health rule: a NodePort Traefik never publishes `status.loadBalancer.ingress`, so the built-in check would stay `Progressing` forever.
- Grafana 13 needs about 1 CPU at startup; a `200m` limit causes `ProgressDeadlineExceeded`. Keep the raised Grafana limit from `monitoring/values.yaml`.
- No passwords or tokens are stored in this repository. Admin passwords live only in `~/.argocd-admin-password` and `~/.grafana-admin-password`.
