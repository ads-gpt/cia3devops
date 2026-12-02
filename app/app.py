"""CIA 3 DevOps demo web app.

Reads non-sensitive settings from environment variables (ConfigMap) and
credentials from environment variables / mounted files (Secret), so every
Kubernetes resource used in the assignment is visible on the page.
"""
import os
import socket
import sys
import time
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template

app = Flask(__name__)

START_TIME = time.time()
SECRET_DIR = os.getenv("SECRET_DIR", "/etc/webapp-secret")
REQUIRED_SECRETS = ["DB_USER", "DB_PASSWORD"]


def check_required_config():
    """Log a clear warning if the Secret has not been injected yet."""
    missing = [k for k in REQUIRED_SECRETS if not os.getenv(k)]
    if missing:
        print(f"WARNING: secret value(s) not set: {', '.join(missing)} "
              "(create the 'webapp-secret' Secret and restart the Deployment)", file=sys.stderr, flush=True)
    else:
        print("Config check OK: secrets loaded", flush=True)


def mask(value):
    if not value:
        return "(not set)"
    return value[:2] + "*" * max(len(value) - 2, 4)


def config_values():
    return {
        "APP_NAME": os.getenv("APP_NAME", "cia3-webapp"),
        "APP_ENV": os.getenv("APP_ENV", "(not set)"),
        "APP_VERSION": os.getenv("APP_VERSION", "(not set)"),
        "APP_MESSAGE": os.getenv("APP_MESSAGE", "(ConfigMap not loaded)"),
        "APP_COLOR": os.getenv("APP_COLOR", "#64748b"),
    }


def secret_values():
    mounted = []
    if os.path.isdir(SECRET_DIR):
        mounted = sorted(f for f in os.listdir(SECRET_DIR) if not f.startswith(".."))
    return {
        "DB_USER": os.getenv("DB_USER", "(not set)"),
        "DB_PASSWORD": mask(os.getenv("DB_PASSWORD")),
        "API_KEY": mask(os.getenv("API_KEY")),
        "mounted_files": mounted,
    }


@app.route("/")
def index():
    return render_template(
        "index.html",
        config=config_values(),
        secret=secret_values(),
        pod=socket.gethostname(),
        uptime=int(time.time() - START_TIME),
        now=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


@app.route("/health")
def health():
    """Liveness probe."""
    return jsonify(status="UP"), 200


@app.route("/ready")
def ready():
    """Readiness probe."""
    return jsonify(status="READY", pod=socket.gethostname()), 200


@app.route("/api/info")
def info():
    return jsonify(
        pod=socket.gethostname(),
        uptime_seconds=int(time.time() - START_TIME),
        config=config_values(),
        secret=secret_values(),
    )


check_required_config()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
