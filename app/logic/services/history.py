"""History service for execution tracking using SQLAlchemy + SQLite."""

import datetime
import uuid
from typing import Any

from app.logic.models.execution import ExecutionRecord
from app.logic.services.database import get_session_factory, init_db


class HistoryService:
    """Service to handle saving and retrieving execution histories.

    Uses SQLAlchemy with a SQLite backend to persist execution records.
    """

    def __init__(self) -> None:
        """Initialize history service and ensure the database tables exist."""
        init_db()
        self._session_factory = get_session_factory()

    def save_execution(
        self,
        project_key: str,
        release_name: str,
        status: str,
        *,
        report_summary: dict[str, Any],
        logs: list[str],
        execution_id: str | None = None,
        duration_seconds: float | None = None,
    ) -> str:
        """Save an execution record and return its ID.

        If an execution with the same ID already exists, it will be updated
        (used for upgrading status from 'success' to 'partial').

        Args:
            project_key: The project key.
            release_name: The release name.
            status: Execution status.
            report_summary: JSON summary.
            logs: Execution logs list.
            execution_id: Optional ID.
            duration_seconds: Optional execution duration in seconds.

        Returns:
            The execution ID.
        """
        execution_id = execution_id or str(uuid.uuid4())

        with self._session_factory() as session:
            # Check if record already exists (for upsert on partial status)
            existing = session.get(ExecutionRecord, execution_id)

            if existing:
                existing.status = status
                existing.report_summary = report_summary
                existing.logs = logs
                existing.duration_seconds = duration_seconds
                existing.timestamp = datetime.datetime.now().isoformat()
            else:
                record = ExecutionRecord(
                    id=execution_id,
                    timestamp=datetime.datetime.now().isoformat(),
                    project_key=project_key,
                    release_name=release_name,
                    status=status,
                    duration_seconds=duration_seconds,
                )
                record.report_summary = report_summary
                record.logs = logs
                session.add(record)

            session.commit()

        return execution_id

    def list_executions(self) -> list[dict[str, Any]]:
        """List all executions, sorted by timestamp descending.

        Returns:
            List of execution metadata dictionaries.
        """
        with self._session_factory() as session:
            records = session.query(ExecutionRecord).order_by(ExecutionRecord.timestamp.desc()).all()
            return [r.to_list_dict() for r in records]

    def get_execution(self, execution_id: str) -> dict[str, Any] | None:
        """Get full details of a specific execution.

        Args:
            execution_id: The ID to fetch.

        Returns:
            The execution details or None if not found.
        """
        with self._session_factory() as session:
            record = session.get(ExecutionRecord, execution_id)
            if record is None:
                return None
            return record.to_dict()

    def delete_execution(self, execution_id: str) -> bool:
        """Delete a specific execution record.

        Args:
            execution_id: The ID to delete.

        Returns:
            True if the record was deleted, False if not found.
        """
        with self._session_factory() as session:
            record = session.get(ExecutionRecord, execution_id)
            if record is None:
                return False
            session.delete(record)
            session.commit()
            return True

    def delete_all_executions(self) -> int:
        """Delete all execution records.

        Returns:
            The number of records deleted.
        """
        with self._session_factory() as session:
            count = session.query(ExecutionRecord).delete()
            session.commit()
            return count

    def count_executions(self) -> int:
        """Count the total number of execution records.

        Returns:
            The total count.
        """
        with self._session_factory() as session:
            return session.query(ExecutionRecord).count()
