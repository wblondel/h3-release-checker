"""Module processing."""
import sqlite3
import typing

from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine, select

from release_check.web.api.v1.models import Task
from release_check.web.core.config import settings

engine = create_engine(
    settings.get_database_url(),
    connect_args=settings.get_database_connect_args(),
    poolclass=StaticPool,
)


def setup_sqlite_for_wal(dbapi_connection: typing.Any, _connection_record: typing.Any) -> None:  # noqa: ANN401
    """Set up SQLite for WAL mode."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.close()


# Shared database creation method
def create_db_and_tables() -> None:
    """Create database and tables."""
    from sqlalchemy import event
    event.listen(engine, "connect", setup_sqlite_for_wal)

    SQLModel.metadata.create_all(engine)


def set_running_tasks_as_cancelled(get_direct_session: typing.Callable) -> None:
    """Set running tasks as cancelled."""
    session = get_direct_session()

    stmt = select(Task).where(Task.status == "running")
    tasks = session.exec(stmt).all()

    for task in tasks:
        task.status = "cancelled"
        session.add(task)
        session.commit()
        session.refresh(task)
