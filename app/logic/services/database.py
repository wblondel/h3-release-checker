"""Database engine and session management using SQLAlchemy."""

from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.logic.config import config
from app.logic.models.execution import Base

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Get or create the SQLAlchemy engine (singleton).

    Returns:
        The SQLAlchemy engine instance.
    """
    global _engine  # noqa: PLW0603
    if _engine is None:
        db_path = config.filesystem.path / "history.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{db_path}", echo=False)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Get or create the session factory (singleton).

    Returns:
        A sessionmaker instance bound to the engine.
    """
    global _SessionLocal  # noqa: PLW0603
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine())
    return _SessionLocal


def init_db() -> None:
    """Create all tables if they don't exist."""
    Base.metadata.create_all(get_engine())


def reset_engine(db_path: Path | None = None) -> None:
    """Reset the engine, optionally pointing to a new database.

    Useful for testing with an in-memory or temporary database.

    Args:
        db_path: Optional path to a SQLite database file.
                 Pass None to use the default from config.
    """
    global _engine, _SessionLocal  # noqa: PLW0603
    _engine = create_engine(f"sqlite:///{db_path}", echo=False) if db_path is not None else None
    _SessionLocal = None
