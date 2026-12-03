"""Web UI, REST API, health probes and the /metrics endpoint."""

import time

from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .db import PRIORITIES, STATUSES, Task, count_by_status, db_ok
from .metrics import REGISTRY, TASKS_COMPLETED, TASKS_CREATED, TASKS_DELETED

bp = Blueprint("main", __name__)


def session():
    return current_app.extensions["session_factory"]()


def version_info():
    cfg = current_app.config
    return {
        "version": cfg["APP_VERSION"],
        "commit": cfg["GIT_SHA"],
        "environment": cfg["APP_ENV"],
        "pod": cfg["POD_NAME"],
        "uptime_seconds": int(time.time() - cfg["START_TIME"]),
    }


# ---------- UI ----------
@bp.get("/")
def index():
    return render_template("index.html", info=version_info(), banner=current_app.config["BANNER"])


# ---------- REST API ----------
@bp.get("/api/tasks")
def list_tasks():
    s = session()
    try:
        q = s.query(Task)
        status = request.args.get("status")
        if status:
            if status not in STATUSES:
                abort(400, description=f"status must be one of {', '.join(STATUSES)}")
            q = q.filter(Task.status == status)
        return jsonify([t.to_dict() for t in q.order_by(Task.id).all()])
    finally:
        s.close()


@bp.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    priority = data.get("priority", "medium")
    if not title:
        abort(400, description="title is required")
    if len(title) > 200:
        abort(400, description="title must be at most 200 characters")
    if priority not in PRIORITIES:
        abort(400, description=f"priority must be one of {', '.join(PRIORITIES)}")
    s = session()
    try:
        task = Task(title=title, priority=priority, status="todo")
        s.add(task)
        s.commit()
        TASKS_CREATED.labels(priority).inc()
        return jsonify(task.to_dict()), 201
    finally:
        s.close()


@bp.patch("/api/tasks/<int:task_id>")
def update_task(task_id):
    data = request.get_json(silent=True) or {}
    s = session()
    try:
        task = s.get(Task, task_id)
        if task is None:
            abort(404, description="task not found")
        if "status" in data:
            if data["status"] not in STATUSES:
                abort(400, description=f"status must be one of {', '.join(STATUSES)}")
            if data["status"] == "done" and task.status != "done":
                TASKS_COMPLETED.inc()
            task.status = data["status"]
        if "priority" in data:
            if data["priority"] not in PRIORITIES:
                abort(400, description=f"priority must be one of {', '.join(PRIORITIES)}")
            task.priority = data["priority"]
        if "title" in data:
            title = str(data["title"]).strip()
            if not title or len(title) > 200:
                abort(400, description="title must be 1-200 characters")
            task.title = title
        s.commit()
        return jsonify(task.to_dict())
    finally:
        s.close()


@bp.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    s = session()
    try:
        task = s.get(Task, task_id)
        if task is None:
            abort(404, description="task not found")
        s.delete(task)
        s.commit()
        TASKS_DELETED.inc()
        return "", 204
    finally:
        s.close()


@bp.get("/api/stats")
def stats():
    """Board summary used by the progress bar (added in v1.1.0)."""
    counts = count_by_status(current_app)
    total = sum(counts.values())
    done_pct = round(100 * counts["done"] / total) if total else 0
    return jsonify(total=total, by_status=counts, done_percent=done_pct)


@bp.get("/api/version")
def version():
    return jsonify(version_info())


# ---------- probes & metrics ----------
@bp.get("/health")
def health():
    """Liveness: the process is up (does not depend on the database)."""
    return jsonify(status="UP")


@bp.get("/ready")
def ready():
    """Readiness: only receive traffic when the database is reachable."""
    if db_ok(current_app):
        return jsonify(status="READY", database="UP")
    return jsonify(status="NOT_READY", database="DOWN"), 503


@bp.get("/metrics")
def metrics():
    return Response(generate_latest(REGISTRY), mimetype=CONTENT_TYPE_LATEST)


@bp.app_errorhandler(400)
@bp.app_errorhandler(404)
@bp.app_errorhandler(405)
def client_error(err):
    return jsonify(error=err.description if hasattr(err, "description") else str(err)), err.code


@bp.app_errorhandler(500)
def server_error(err):
    current_app.logger.exception("unhandled error: %s", err)
    return jsonify(error="internal server error"), 500
