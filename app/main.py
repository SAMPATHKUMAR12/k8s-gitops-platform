import os

from fastapi import FastAPI
from prometheus_client import Counter, make_asgi_app

APP_VERSION = os.getenv("APP_VERSION", "dev")

app = FastAPI(title="k8s-gitops-platform", version=APP_VERSION)
REQUESTS = Counter("app_requests_total", "Total requests", ["endpoint"])

# Prometheus metrics are served at /metrics/
app.mount("/metrics", make_asgi_app())


@app.get("/")
def root():
    REQUESTS.labels(endpoint="/").inc()
    return {"message": "Hello from k8s-gitops-platform", "version": APP_VERSION}


@app.get("/health")
def health():
    return {"status": "ok"}
