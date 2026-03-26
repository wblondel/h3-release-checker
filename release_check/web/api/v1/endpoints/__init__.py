"""Package initialization."""
# ruff: noqa: RUF067
from fastapi import APIRouter

from .server import server_router
from .tasks import tasks_router

router = APIRouter(prefix="/v1")
router.include_router(tasks_router)
router.include_router(server_router)
