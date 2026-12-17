# Monitoring

The app is monitored by [kube-prometheus-stack](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
(Prometheus, Grafana, Alertmanager, Prometheus Operator).

## Install (before syncing the app with `serviceMonitor.enabled: true`)

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace
```

The release name must be `monitoring`: Prometheus selects ServiceMonitors and
PrometheusRules labelled `release: monitoring`.

## What the chart adds

- `ServiceMonitor`: scrapes the app's `/metrics/` endpoint every 15 seconds
- `PrometheusRule`: `AppDown` fires when no instance is healthy for 1 minute

## Access

```bash
# Prometheus: http://localhost:9090
kubectl port-forward svc/monitoring-kube-prometheus-prometheus -n monitoring 9090:9090

# Grafana: http://localhost:3000 (user: admin)
kubectl -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 -d; echo
kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80
```
