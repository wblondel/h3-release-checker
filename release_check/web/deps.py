from typing import Annotated

from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from .db.database import engine


def get_templates(request: Request) -> Jinja2Templates:
    return request.app.state.templates


def get_session():
    """FastAPI dependency for routes."""
    with Session(engine) as session:
        yield session


def get_direct_session():
    """Direct session factory for scheduled tasks."""
    return Session(engine)


# Type alias for templates dependency
Jinja2TemplatesDep = Annotated[Jinja2Templates, Depends(get_templates)]
SessionDep = Annotated[Session, Depends(get_session)]
