"""Package initialization."""
# ruff: noqa: RUF067
from fastapi import APIRouter

from .index import home_router

router = APIRouter()
router.include_router(home_router)
