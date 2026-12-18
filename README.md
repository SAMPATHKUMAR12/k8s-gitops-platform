# k8s-gitops-platform

![CI](https://github.com/SAMPATHKUMAR12/k8s-gitops-platform/actions/workflows/ci.yml/badge.svg)

End-to-end cloud-native delivery on Kubernetes: every `git push` is linted, tested,
security-scanned, built and deployed automatically through GitOps, then monitored with
Prometheus and Grafana, with alerting when the app goes down. No manual deploy steps.

## Architecture

### Overview

![k8s-gitops-platform architecture](docs/images/architecture.svg)

### Delivery flow

```mermaid
flowchart LR
  dev[git push / PR merge] --> ci[GitHub Actions<br/>ruff · pytest · Trivy · build]
  ci --> ghcr[(GHCR<br/>image:commit-SHA)]
  ci -->|bot commits new tag| git[Helm values in Git]
  git --> argo[ArgoCD]
  argo -->|sync| k8s[Kubernetes on minikube<br/>Helm release]
  ghcr --> k8s
  k8s -->|/metrics/ every 15s| prom[Prometheus]
  prom --> graf[Grafana dashboard]
  prom --> alert[AppDown alert<br/>Alertmanager]
```

## Tech stack

| Area | Tools |
|---|---|
| App | Python, FastAPI, prometheus-client |
| Container | Docker (multi-stage, non-root) |
| CI | GitHub Actions, ruff, pytest, Trivy |
| Registry | GitHub Container Registry (GHCR) |
| Deployment | Helm, ArgoCD (GitOps), Kubernetes (minikube) |
| Observability | Prometheus, Grafana, Alertmanager (kube-prometheus-stack), ServiceMonitor, PrometheusRule |

## How it works

1. A pull request runs lint, tests, image build and a Trivy scan. Merging happens only with green checks.
2. On `main`, the image is pushed to GHCR, tagged with the commit SHA.
3. CI commits the new tag to `helm/k8s-gitops-platform/values.yaml`.
4. ArgoCD detects the change and rolls out the new version, with self-heal and prune enabled.
5. A `ServiceMonitor` (part of the Helm chart) tells Prometheus to scrape the app's `/metrics/` endpoint every 15 seconds.
6. Grafana shows traffic, healthy instances, memory, CPU and restarts; a `PrometheusRule` fires `AppDown` when no instance is healthy for 1 minute.

## Screenshots

**ArgoCD:** the app tree, including the ServiceMonitor and PrometheusRule deployed from Git

![ArgoCD application tree](docs/images/argocd.png)

**Grafana:** traffic, healthy instances, memory, CPU and restarts

![Grafana dashboard](docs/images/grafana-dashboard.png)

**Outage test:** scaling to 0 replicas through Git turns the dashboard red and fires `AppDown`

![Grafana during outage](docs/images/grafana-outage.png)

![AppDown alert firing](docs/images/alert-firing.png)

## Monitoring

| What | How |
|---|---|
| Metrics collection | `ServiceMonitor` selects the `web` Service by label and scrapes the named `http` port at `/metrics/` |
| App metric | `app_requests_total` counter from `prometheus-client` |
| Dashboard | Requests per second, healthy instances, pod memory, pod CPU, container restarts ([dashboard.json](monitoring/dashboard.json)) |
| Alert | `AppDown`: `absent(up{service="web"} == 1)` for 1 minute, severity `critical` |
| Toggle | `serviceMonitor.enabled` in `values.yaml` |

Key PromQL queries:

```promql
sum(rate(app_requests_total[1m]))           # requests per second
sum(up{service="web"}) or vector(0)         # healthy instances (0 when all pods are gone)
sum by (pod) (container_memory_working_set_bytes{namespace="demo", container="app"})
```

The alert was tested end to end by setting `replicaCount: 0` through a pull request: ArgoCD
removed the pods, Grafana showed 0 healthy instances, and `AppDown` went from pending to firing.
Restoring 2 replicas through another pull request resolved it.

## Run it locally

Prerequisites: Docker Desktop, minikube, kubectl, Helm.

```bash
minikube start --driver=docker --cpus=2 --memory=6144

# 1. Monitoring stack (install before the app, it provides the ServiceMonitor and PrometheusRule types)
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

# 2. ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# 3. Deploy the app via GitOps
kubectl apply -f argocd/application.yaml

# 4. Access the app
kubectl port-forward svc/web 8080:80 -n demo
curl http://localhost:8080/
```

Web UIs:

```bash
# ArgoCD: https://localhost:8081 (user: admin)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
kubectl port-forward svc/argocd-server -n argocd 8081:443

# Grafana: http://localhost:3000 (user: admin), import monitoring/dashboard.json
kubectl -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 -d; echo
kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80

# Prometheus: http://localhost:9090
kubectl port-forward svc/monitoring-kube-prometheus-prometheus -n monitoring 9090:9090
```

## Design decisions

- **GitOps:** Git is the single source of truth. Deploy = merge; rollback = `git revert` of the tag commit. CI never needs cluster credentials.
- **Immutable image tags:** every deploy uses the commit SHA, so what runs is always traceable to a commit.
- **Security gate:** Trivy blocks images with fixable HIGH/CRITICAL CVEs. On the first run it caught 10 (OpenSSL, zstd, Starlette), fixed by applying OS security updates in the Dockerfile and upgrading FastAPI/Starlette.
- **Supply chain:** the Trivy action was updated after the March 2026 trivy-action tag compromise; in production, actions should be pinned to commit SHAs.
- **Hardened pods:** non-root user (UID 10001), read-only root filesystem, no privilege escalation, resource requests/limits, readiness and liveness probes.
- **Self-healing:** manual changes in the cluster (for example scaling replicas by hand) are reverted by ArgoCD to match Git.
- **Monitoring as code:** the ServiceMonitor and alert rule live in the Helm chart and are deployed by ArgoCD like the app itself; the dashboard is versioned as JSON.

## Repository structure

```
app/                         FastAPI service with Prometheus metrics
tests/                       pytest tests
Dockerfile                   multi-stage, non-root image
.github/workflows/ci.yml     CI: lint, test, scan, build, push, bump tag
helm/k8s-gitops-platform/    Helm chart (Deployment, Service, ServiceMonitor, PrometheusRule)
argocd/application.yaml      ArgoCD Application
monitoring/                  monitoring setup notes and Grafana dashboard JSON
docs/images/                 screenshots
```

## What I would add next

- Ingress with TLS (ingress-nginx and cert-manager)
- Horizontal Pod Autoscaler with a load test
- Deployment test in CI on a kind cluster
- Secrets management with Sealed Secrets or External Secrets
- Canary releases with Argo Rollouts
- Alert routing from Alertmanager to Slack or email