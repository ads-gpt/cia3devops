"""TaskBoard: a small Kanban-style task tracker used for the CIA 3 DevOps mini project."""

import logging
import os
import socket
import time

from flask import Flask

from .db import init_db
from .metrics import init_metrics
from .routes import bp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_version():
    try:
        with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "dev"


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE_URL=os.getenv("DATABASE_URL", "sqlite:///taskboard.db"),
        APP_ENV=os.getenv("APP_ENV", "development"),
        APP_VERSION=os.getenv("APP_VERSION") or read_version(),
        GIT_SHA=os.getenv("GIT_SHA", "local")[:7],
        BANNER=os.getenv("BANNER", ""),
        POD_NAME=os.getenv("POD_NAME", socket.gethostname()),
        START_TIME=time.time(),
    )
    if config:
        app.config.update(config)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    init_db(app)
    init_metrics(app)
    app.register_blueprint(bp)
    app.logger.info(
        "TaskBoard %s (commit %s) started in %s mode",
        app.config["APP_VERSION"],
        app.config["GIT_SHA"],
        app.config["APP_ENV"],
    )
    return app
