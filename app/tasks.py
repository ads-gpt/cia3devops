"""One-off / scheduled tasks run by the Kubernetes Job and CronJob.

Usage:
    python tasks.py init     # one-time setup task (Job)
    python tasks.py report   # periodic task (CronJob)
"""
import os
import sys
import time
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def init_task():
    print(f"[{now()}] Job started: one-time initialisation", flush=True)
    print(f"Environment : {os.getenv('APP_ENV', '(not set)')}", flush=True)
    print(f"App version : {os.getenv('APP_VERSION', '(not set)')}", flush=True)
    print(f"DB user     : {os.getenv('DB_USER', '(not set)')}", flush=True)
    steps = ["Validating configuration", "Creating database schema",
             "Seeding default data", "Warming cache", "Writing audit log"]
    for i, step in enumerate(steps, 1):
        print(f"  [{i}/{len(steps)}] {step} ... done", flush=True)
        time.sleep(2)
    print(f"[{now()}] Job completed successfully", flush=True)


def report_task():
    print(f"[{now()}] Scheduled report generated for env={os.getenv('APP_ENV', '(not set)')}", flush=True)


TASKS = {"init": init_task, "report": report_task}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "init"
    if name not in TASKS:
        print(f"Unknown task '{name}'. Choose one of: {', '.join(TASKS)}", file=sys.stderr)
        sys.exit(2)
    TASKS[name]()
