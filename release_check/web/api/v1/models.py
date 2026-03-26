"""Module processing."""
import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import UnicodeText, text
from sqlalchemy.orm import declarative_mixin
from sqlmodel import Field, SQLModel


@declarative_mixin
class UUIDFieldMixin(BaseModel):
    """Mixin to provide a UUID primary key field."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)


@declarative_mixin
class CreatedAtFieldsMixin(BaseModel):
    """Mixin to provide a created_at timestamp field."""

    created_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("CURRENT_TIMESTAMP"),
        },
    )


@declarative_mixin
class UpdatedAtFieldsMixin(BaseModel):
    """Mixin to provide an updated_at timestamp field."""

    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("CURRENT_TIMESTAMP"),
            "onupdate": text("CURRENT_TIMESTAMP"),
        },
    )


class Task(SQLModel, UUIDFieldMixin, CreatedAtFieldsMixin, UpdatedAtFieldsMixin, table=True):
    """Database model for tasks."""

    __tablename__ = "tasks"

    status: str = Field(index=True)
    progress: int = Field(default=None, nullable=True)
    output: str | None = Field(default=None, nullable=True, sa_type=UnicodeText)
    error: str | None = Field(default=None, nullable=True, sa_type=UnicodeText)


class TaskCreate(SQLModel, table=False):
    """Model for creating tasks via the API."""

    group: str
    command: str
    args: list[str] | None
