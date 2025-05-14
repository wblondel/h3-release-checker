import importlib.metadata

from fastapi import APIRouter, Request
from sqlmodel import select
from starlette.responses import HTMLResponse

from ... import deps
from ...api.v1.endpoints.tasks import check_if_exists
from ...api.v1.models import Task
from ...deps import SessionDep

try:
    package_version = importlib.metadata.version("release-check")
except Exception:
    package_version = "N/A"

home_router = APIRouter(
    tags=['index'],
    responses={404: {"description": "Not found"}}
)


@home_router.get("/", response_class=HTMLResponse)
async def home(request: Request, templates: deps.Jinja2TemplatesDep, session: SessionDep):
    # First, we check if we already have a running task
    statement = select(Task).where(Task.status != "completed")
    is_task_running = check_if_exists(session, statement)

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html.jinja2",
        context={
            "is_task_running": is_task_running,
            "package_version": package_version,
        },
    )
