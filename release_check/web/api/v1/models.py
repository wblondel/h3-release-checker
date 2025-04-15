import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel
from sqlalchemy import UnicodeText, text
from sqlalchemy.orm import declarative_mixin
from sqlmodel import Field, SQLModel


@declarative_mixin
class UUIDFieldMixin(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)


@declarative_mixin
class CreatedAtFieldsMixin(BaseModel):
    created_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("CURRENT_TIMESTAMP"),
        }
    )


@declarative_mixin
class UpdatedAtFieldsMixin(BaseModel):
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("CURRENT_TIMESTAMP"),
            "onupdate": text("CURRENT_TIMESTAMP"),
        }
    )


class Task(SQLModel, UUIDFieldMixin, CreatedAtFieldsMixin, UpdatedAtFieldsMixin, table=True):
    __tablename__ = "tasks"

    status: str = Field(index=True)
    progress: int = Field(default=None, nullable=True)
    output: str | None = Field(default=None, nullable=True, sa_type=UnicodeText)
    error: str | None = Field(default=None, nullable=True, sa_type=UnicodeText)


class TaskCreate(SQLModel, table=False):
    group: str
    command: str
    args: Optional[list[str]]
