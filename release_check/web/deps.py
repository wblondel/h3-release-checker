"""Module processing."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from .db.database import engine


def get_templates(request: Request) -> Jinja2Templates:
    """Get templates.

    Returns:
        Jinja2Templates: The template object.
    """
    return request.app.state.templates


def get_session() -> Iterator[Session]:
    """FastAPI dependency for routes.

    Yields:
        Session: A thread-safe database session.
    """
    with Session(engine) as session:
        yield session


def get_direct_session() -> Session:
    """Direct session factory for scheduled tasks.

    Returns:
        Session: A new, independent database session instance.
    """
    return Session(engine)


# Type alias for templates dependency
Jinja2TemplatesDep = Annotated[Jinja2Templates, Depends(get_templates)]
SessionDep = Annotated[Session, Depends(get_session)]
