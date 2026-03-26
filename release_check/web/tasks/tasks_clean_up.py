"""Task cleanup module for removing expired tasks from the database."""
import datetime
from collections.abc import Callable

from sqlmodel import Session, or_, select

from release_check.web.api.v1.models import Task
from release_check.web.core.config import settings


def run_tasks_clean_up(get_direct_session: Callable[[], Session]) -> None:
    """Remove tasks that are older than the TTL from the database.

    Executes cleanup for tasks that are either completed or canceled and older than a
    predefined time-to-live (TASK_TTL) threshold.

    Args:
        get_direct_session (Callable[[], Session]): A callable that returns a database
            session to interact with.
    """
    session = get_direct_session()

    try:
        time_threshold = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=settings.TASK_TTL)

        stmt = (select(Task)
                .where(or_(Task.status == "completed", Task.status == "cancelled"))
                .where(Task.created_at < time_threshold)
                )

        tasks_to_delete = session.exec(stmt).all()

        for task in tasks_to_delete:
            session.delete(task)

        if tasks_to_delete:
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
