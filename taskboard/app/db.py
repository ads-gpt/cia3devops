"""Database layer: SQLAlchemy model + session handling (PostgreSQL in Kubernetes, SQLite for tests)."""

import logging
import time
from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, create_engine, func, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

log = logging.getLogger(__name__)

STATUSES = ("todo", "doing", "done")
PRIORITIES = ("low", "medium", "high")


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(UTC)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    status: Mapped[str] = mapped_column(String(10), default="todo", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


def init_db(app):
    url = app.config["DATABASE_URL"]
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite") and ":memory:" in url:
        kwargs.update(connect_args={"check_same_thread": False}, poolclass=StaticPool)
    elif url.startswith("postgresql"):
        kwargs.update(pool_size=5, max_overflow=5, connect_args={"connect_timeout": 3})
    engine = create_engine(url, **kwargs)
    app.extensions["engine"] = engine
    app.extensions["session_factory"] = sessionmaker(bind=engine, expire_on_commit=False)

    # The database may still be starting when the pod starts, so retry the schema creation.
    for attempt in range(1, 31):
        try:
            Base.metadata.create_all(engine)
            log.info("database ready (%s)", engine.url.render_as_string(hide_password=True))
            return
        except Exception as exc:  # noqa: BLE001 - log and retry any connection error
            log.warning("database not ready (attempt %d/30): %s", attempt, exc.__class__.__name__)
            time.sleep(2)
    raise RuntimeError("database unavailable after 30 attempts")


def db_ok(app):
    try:
        with app.extensions["engine"].connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


def count_by_status(app):
    counts = dict.fromkeys(STATUSES, 0)
    session = app.extensions["session_factory"]()
    try:
        for status, n in session.execute(select(Task.status, func.count()).group_by(Task.status)):
            counts[status] = n
    finally:
        session.close()
    return counts
