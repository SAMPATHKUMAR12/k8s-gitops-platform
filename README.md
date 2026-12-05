cat > README.md <<'EOF'
# k8s-gitops-platform

![CI](https://github.com/SAMPATHKUMAR12/k8s-gitops-platform/actions/workflows/ci.yml/badge.svg)

End-to-end cloud-native delivery on Kubernetes: every `git push` is linted, tested,
security-scanned, built, and deployed through GitOps, then monitored with
Prometheus and Grafana. No manual deploy steps.

## Architecture

```mermaid
flowchart LR
  dev[git push / PR merge] --> ci[GitHub Actions<br/>ruff · pytest · Trivy · build]
  ci --> ghcr[(GHCR<br/>image:commit-SHA)]
  ci -->|bot commits new tag| git[Helm values in Git]
  git --> argo[ArgoCD]
  argo -->|sync| k8s[Kubernetes on minikube<br/>Helm release]
  ghcr --> k8s
  k8s -->|/metrics| prom[Prometheus]
  prom --> graf[Grafana dashboards]
  prom --> alert[AppDown alert]
```

## Tech stack

| Area | Tools |
|---|---|
| App | Python, FastAPI, prometheus-client |
| Container | Docker (multi-stage, non-root) |
| CI | GitHub Actions, ruff, pytest, Trivy |
| Registry | GitHub Container Registry (GHCR) |
| Deployment | Helm, ArgoCD (GitOps), Kubernetes (minikube) |
| Observability | Prometheus, Grafana, PrometheusRule alerting |

## How it works

1. A pull request runs lint, tests, image build and a Trivy scan. Merging is only possible with green checks.
2. On `main`, the image is pushed to GHCR, tagged with the commit SHA.
3. CI commits the new tag to `helm/k8s-gitops-platform/values.yaml`.
4. ArgoCD detects the change and rolls out the new version (self-heal and prune enabled).
5. Prometheus scrapes `/metrics/` through a ServiceMonitor; Grafana visualises traffic and resource usage; `AppDown` fires if no instance is healthy for 1 minute.

## Screenshots

| ArgoCD | Grafana |
|---|---|
| ![ArgoCD](docs/images/argocd.png) | ![Grafana](docs/images/grafana.png) |

Alert firing when replicas are scaled to 0:

![AppDown alert](docs/images/alert-firing.png)

## Run it locally

Prerequisites: Docker Desktop, minikube, kubectl, Helm.

```bash
minikube start --driver=docker --cpus=2 --memory=6144

# Monitoring stack
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

# ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Deploy the app via GitOps
kubectl apply -f argocd/application.yaml

# Access
kubectl port-forward svc/web 8080:80 -n demo
curl http://localhost:8080/
```

## Design decisions

- **GitOps:** Git is the single source of truth. Deploy = merge; rollback = `git revert`. CI never needs cluster credentials.
- **Immutable image tags:** every deploy uses the commit SHA, so what runs is always traceable to a commit.
- **Security gate:** Trivy blocks images with fixable HIGH/CRITICAL CVEs. On the first run it caught 10 (OpenSSL, zstd, Starlette), fixed by OS patching in the Dockerfile and upgrading FastAPI/Starlette.
- **Supply chain:** the Trivy action was updated after the March 2026 trivy-action tag compromise; production setups should pin actions to commit SHAs.
- **Hardened pods:** non-root user (UID 10001), read-only root filesystem, no privilege escalation, resource requests/limits, readiness and liveness probes.

## Repository structure
