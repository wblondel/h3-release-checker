"""Application entrypoint and initialization logic."""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from release_check.web.deps import get_direct_session

from .api.v1.endpoints import router as v1_router
from .db.database import create_db_and_tables, set_running_tasks_as_cancelled
from .frontend.endpoints import router as frontend_router
from .tasks import register_tasks

BASE_PATH = Path(__file__).resolve().parent


class StaticFilesWithoutCaching(StaticFiles):
    """Handles serving of static files without caching behavior.

    This class inherits from `StaticFiles` and overrides the caching behavior
    to ensure that static files are always served without being marked as
    modified.

    Attributes:
        inherit all attributes from `StaticFiles`.
    """
    def is_not_modified(self, *args: object, **kwargs: object) -> bool:
        """Prevent caching by always returning False.

        Args:
            *args (object): Variable length argument list.
            **kwargs (object): Arbitrary keyword arguments.

        Returns:
            bool: Always False to ensure the client receives a fresh copy of the file.
        """
        return super().is_not_modified(*args, **kwargs) and False


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:  # noqa: RUF029
    """Handles the full application lifecycle by managing startup and shutdown routines.

    This function is an asynchronous context manager that executes the necessary
    initialization and cleanup logic for the application. During startup, it sets up
    the database, adjusts task states, and starts scheduled tasks. During shutdown,
    it ensures the proper termination of scheduled tasks.

    Args:
        _: FastAPI
            The FastAPI instance. The parameter is unused.

    Yields:
        None: Used to signal the application lifecycle states between startup and
        shutdown.
    """
    # Startup code
    create_db_and_tables()
    set_running_tasks_as_cancelled(get_direct_session)

    # Register and start all scheduled tasks, passing the direct session factory
    scheduler = register_tasks(get_direct_session)
    scheduler.start()

    yield

    # Shutdown code
    scheduler.shutdown()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFilesWithoutCaching(directory=str(BASE_PATH / "static")), name="static")
app.state.templates = Jinja2Templates(directory=str(BASE_PATH / "templates"))
app.include_router(v1_router)
app.include_router(frontend_router)
