"""SQLAlchemy model for execution history records."""

import json
from typing import Any

from sqlalchemy import Float, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""


class ExecutionRecord(Base):
    """Represents a single release check execution in the database.

    Attributes:
        id: Unique execution identifier (UUID).
        timestamp: ISO 8601 timestamp of the execution.
        project_key: The Jira project key (e.g. 'ET').
        release_name: The release name (e.g. 'H3-2026.04').
        status: Execution status ('success', 'partial', or 'error').
        report_summary_json: JSON-serialized report summary data.
        logs_json: JSON-serialized list of execution log lines.
        duration_seconds: Execution duration in seconds, if available.
    """

    __tablename__ = "executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(50), index=True)
    project_key: Mapped[str] = mapped_column(String(20))
    release_name: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), index=True)
    report_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    logs_json: Mapped[str] = mapped_column(Text, default="[]")
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    @property
    def report_summary(self) -> dict[str, Any]:
        """Deserialize the report summary from JSON.

        Returns:
            The report summary as a dictionary.
        """
        return json.loads(self.report_summary_json)

    @report_summary.setter
    def report_summary(self, value: dict[str, Any]) -> None:
        """Serialize the report summary to JSON.

        Args:
            value: The report summary dictionary.
        """
        self.report_summary_json = json.dumps(value, default=str)

    @property
    def logs(self) -> list[str]:
        """Deserialize the logs from JSON.

        Returns:
            The logs as a list of strings.
        """
        return json.loads(self.logs_json)

    @logs.setter
    def logs(self, value: list[str]) -> None:
        """Serialize the logs to JSON.

        Args:
            value: The logs as a list of strings.
        """
        self.logs_json = json.dumps(value)

    def to_dict(self) -> dict[str, Any]:
        """Convert the record to a dictionary matching the old JSON format.

        Returns:
            Dictionary representation of the execution record.
        """
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "project_key": self.project_key,
            "release_name": self.release_name,
            "status": self.status,
            "report_summary": self.report_summary,
            "logs": self.logs,
            "duration_seconds": self.duration_seconds,
        }

    def to_list_dict(self) -> dict[str, Any]:
        """Convert to a lightweight dict for the list view (no logs/report).

        Returns:
            Dictionary with metadata fields only.
        """
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "project_key": self.project_key,
            "release_name": self.release_name,
            "status": self.status,
            "duration_seconds": self.duration_seconds,
        }
