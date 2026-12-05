# k8s-gitops-platform

![CI](https://github.com/SAMPATHKUMAR12/k8s-gitops-platform/actions/workflows/ci.yml/badge.svg)

End-to-end cloud-native delivery on Kubernetes: every `git push` is linted, tested,
security-scanned, built, and deployed automatically through GitOps. No manual deploy steps.

## Architecture

```mermaid
flowchart LR
  dev[git push / PR merge] --> ci[GitHub Actions<br/>ruff · pytest · Trivy · build]
  ci --> ghcr[(GHCR<br/>image:commit-SHA)]
  ci -->|bot commits new tag| git[Helm values in Git]
  git --> argo[ArgoCD]
  argo -->|sync| k8s[Kubernetes on minikube<br/>Helm release]
  ghcr --> k8s
```

## Tech stack

| Area | Tools |
|---|---|
| App | Python, FastAPI |
| Container | Docker (multi-stage, non-root) |
| CI | GitHub Actions, ruff, pytest, Trivy |
| Registry | GitHub Container Registry (GHCR) |
| Deployment | Helm, ArgoCD (GitOps), Kubernetes (minikube) |

## How it works

1. A pull request runs lint, tests, image build and a Trivy scan. Merging happens only with green checks.
2. On `main`, the image is pushed to GHCR, tagged with the commit SHA.
3. CI commits the new tag to `helm/k8s-gitops-platform/values.yaml`.
4. ArgoCD detects the change and rolls out the new version, with self-heal and prune enabled.
5. The running version is visible at `/`, which returns the deployed commit SHA.

## Screenshot

![ArgoCD application tree](docs/images/argocd.png)

## Run it locally

Prerequisites: Docker Desktop, minikube, kubectl, Helm.

```bash
minikube start --driver=docker --cpus=2 --memory=4096

# Install ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Deploy the app via GitOps
kubectl apply -f argocd/application.yaml

# Access the app
kubectl port-forward svc/web 8080:80 -n demo
curl http://localhost:8080/
```

ArgoCD UI:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
kubectl port-forward svc/argocd-server -n argocd 8081:443
# open https://localhost:8081 and log in as admin
```

## Design decisions

- **GitOps:** Git is the single source of truth. Deploy = merge; rollback = `git revert` of the tag commit. CI never needs cluster credentials.
- **Immutable image tags:** every deploy uses the commit SHA, so what runs is always traceable to a commit.
- **Security gate:** Trivy blocks images with fixable HIGH/CRITICAL CVEs. On the first run it caught 10 (OpenSSL, zstd, Starlette), fixed by applying OS security updates in the Dockerfile and upgrading FastAPI/Starlette.
- **Supply chain:** the Trivy action was updated after the March 2026 trivy-action tag compromise; in production, actions should be pinned to commit SHAs.
- **Hardened pods:** non-root user (UID 10001), read-only root filesystem, no privilege escalation, resource requests/limits, readiness and liveness probes.
- **Self-healing:** manual changes in the cluster (for example scaling replicas by hand) are reverted by ArgoCD to match Git.

## Repository structure

```
app/                         FastAPI service
tests/                       pytest tests
Dockerfile                   multi-stage, non-root image
.github/workflows/ci.yml     CI: lint, test, scan, build, push, bump tag
helm/k8s-gitops-platform/    Helm chart (Deployment, Service)
argocd/application.yaml      ArgoCD Application
docs/images/                 screenshots
```

## What I would add next

- Monitoring and alerting with Prometheus and Grafana
- Secrets management with Sealed Secrets or External Secrets
- Horizontal Pod Autoscaler
- Canary releases with Argo Rollouts
- Ingress with TLS
- A cloud cluster provisioned with Terraform
