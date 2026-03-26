from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..web.deps import get_direct_session
from .api.v1.endpoints import router as v1_router
from .db.database import create_db_and_tables, set_running_tasks_as_cancelled
from .frontend.endpoints import router as frontend_router
from .tasks import register_tasks

TASK_TTL = 60  # 1 minute in seconds
BASE_PATH = Path(__file__).resolve().parent


class StaticFilesWithoutCaching(StaticFiles):
    def is_not_modified(self, *args, **kwargs) -> bool:
        return super().is_not_modified(*args, **kwargs) and False


@asynccontextmanager
async def lifespan(app: FastAPI):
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
