"""Prometheus instrumentation: HTTP RED metrics, business counters and live gauges."""

import time

from flask import g, request
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram
from prometheus_client.core import GaugeMetricFamily

from .db import count_by_status, db_ok

REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS = Counter(
    "taskboard_http_requests_total", "HTTP requests handled", ["method", "route", "status"], registry=REGISTRY
)
HTTP_LATENCY = Histogram(
    "taskboard_http_request_duration_seconds",
    "HTTP request latency",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
    registry=REGISTRY,
)
TASKS_CREATED = Counter("taskboard_tasks_created_total", "Tasks created", ["priority"], registry=REGISTRY)
TASKS_COMPLETED = Counter("taskboard_tasks_completed_total", "Tasks moved to done", registry=REGISTRY)
TASKS_DELETED = Counter("taskboard_tasks_deleted_total", "Tasks deleted", registry=REGISTRY)
BUILD_INFO = Gauge(
    "taskboard_build_info", "Running version (value is always 1)", ["version", "commit"], registry=REGISTRY
)

SKIP = {"/metrics", "/health", "/ready"}
_collector = None


class BoardCollector:
    """Reads live state from the database on every scrape."""

    def __init__(self, app):
        self.app = app

    def collect(self):
        up = GaugeMetricFamily("taskboard_db_up", "1 if the database answers, else 0")
        tasks = GaugeMetricFamily("taskboard_tasks", "Tasks currently on the board", labels=["status"])
        ok = db_ok(self.app)
        up.add_metric([], 1 if ok else 0)
        if ok:
            for status, n in count_by_status(self.app).items():
                tasks.add_metric([status], n)
        yield up
        yield tasks


def init_metrics(app):
    BUILD_INFO.clear()
    BUILD_INFO.labels(app.config["APP_VERSION"], app.config["GIT_SHA"]).set(1)
    # One collector per process (tests create several apps in the same process).
    global _collector
    if _collector is not None:
        REGISTRY.unregister(_collector)
    _collector = BoardCollector(app)
    REGISTRY.register(_collector)

    @app.before_request
    def _start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def _record(response):
        if request.path not in SKIP and not request.path.startswith("/static"):
            route = request.url_rule.rule if request.url_rule else "unmatched"
            HTTP_LATENCY.labels(route).observe(time.perf_counter() - g.get("start", time.perf_counter()))
            HTTP_REQUESTS.labels(request.method, route, response.status_code).inc()
        return response
