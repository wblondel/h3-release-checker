"""Module for configuring and registering background scheduled tasks."""
import datetime
from collections.abc import Callable
from functools import partial

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlmodel import Session

from .tasks_clean_up import run_tasks_clean_up

scheduler = AsyncIOScheduler(timezone=datetime.UTC)


def register_tasks(get_session: Callable[[], Session]) -> AsyncIOScheduler:
    """Register and schedule periodic tasks using the provided session factory.

    This function sets up and injects the provided session factory into the
    partial functions for task execution. It registers these functions with
    specific intervals to ensure periodic execution using an asynchronous
    scheduler.

    Args:
        get_session (Callable[[], Session]): A callable that returns a SQLAlchemy
            session object when invoked. This session is injected into the tasks
            for managing database interactions.

    Returns:
        AsyncIOScheduler: The scheduler instance configured to manage the registered
            periodic tasks.
    """
    # Create partial functions with the session factory injected
    tasks_clean_up_with_session = partial(run_tasks_clean_up, get_session)

    # Register tasks with appropriate schedules
    scheduler.add_job(tasks_clean_up_with_session, "interval", seconds=10, id="tasks_clean_up")

    return scheduler
