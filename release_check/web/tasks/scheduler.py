import datetime
from functools import partial

from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Create a scheduler instance
scheduler = AsyncIOScheduler(timezone=datetime.UTC)


# Function to register all tasks with the scheduler
def register_tasks(get_session):
    # Import task functions
    from .tasks_clean_up import run_tasks_clean_up

    # Create partial functions with the session factory injected
    tasks_clean_up_with_session = partial(run_tasks_clean_up, get_session)

    # Register tasks with appropriate schedules
    scheduler.add_job(tasks_clean_up_with_session, 'interval', seconds=10, id='tasks_clean_up')

    return scheduler
