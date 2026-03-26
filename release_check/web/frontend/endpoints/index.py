"""Module processing."""
import importlib.metadata
from importlib.metadata import PackageNotFoundError

from fastapi import APIRouter, Request
from sqlmodel import select
from starlette.responses import HTMLResponse

from release_check.web import deps
from release_check.web.api.v1.endpoints.tasks import check_if_exists
from release_check.web.api.v1.models import Task
from release_check.web.deps import SessionDep

try:
    package_version = importlib.metadata.version("release-check")
except PackageNotFoundError:
    package_version = ""

home_router = APIRouter(
    tags=["index"],
    responses={404: {"description": "Not found"}},
)


@home_router.get("/", response_class=HTMLResponse)
async def home(request: Request, templates: deps.Jinja2TemplatesDep, session: SessionDep) -> HTMLResponse:
    """Home page.

    Returns:
        HTMLResponse: The HTML response.
    """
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
