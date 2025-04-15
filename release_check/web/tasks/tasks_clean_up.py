import datetime

from sqlmodel import or_, select

from ..api.v1.models import Task
from ..main import TASK_TTL


async def run_tasks_clean_up(get_direct_session):
    """Remove tasks that are older than the TTL from the database."""
    session = get_direct_session()

    try:
        time_threshold = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=TASK_TTL)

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
