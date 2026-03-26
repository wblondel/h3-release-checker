import sqlite3

from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine, select

from ..api.v1.models import Task
from ..core.config import settings

engine = create_engine(
    settings.get_database_url(),
    connect_args=settings.get_database_connect_args(),
    poolclass=StaticPool
)


# Alternative approach using engine events
def setup_sqlite_for_wal(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.close()


# Shared database creation method
def create_db_and_tables():
    from sqlalchemy import event
    event.listen(engine, "connect", setup_sqlite_for_wal)

    SQLModel.metadata.create_all(engine)


def set_running_tasks_as_cancelled(get_direct_session):
    session = get_direct_session()

    stmt = select(Task).where(Task.status == "running")
    tasks = session.exec(stmt).all()

    for task in tasks:
        task.status = "cancelled"
        session.add(task)
        session.commit()
        session.refresh(task)
