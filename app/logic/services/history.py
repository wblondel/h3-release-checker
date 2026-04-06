"""History service for execution tracking."""

import datetime
import json
import operator
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.logic.config import config


@dataclass
class ExecutionRecord:
    """Record of a task execution."""

    id: str
    timestamp: str
    project_key: str
    release_name: str
    status: str
    report_summary: dict[str, Any]
    logs: list[str]
    duration_seconds: float | None = None


class HistoryService:
    """Service to handle saving and retrieving execution histories."""

    def __init__(self, storage_dir: Path | None = None) -> None:
        """Initialize history service.

        Args:
            storage_dir: Optional override for the storage directory.
        """
        self.storage_dir = storage_dir or (config.filesystem.path / "history")
        self.storage_dir.mkdir(parents=True, exist_ok=True)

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
        timestamp = datetime.datetime.now().isoformat()

        record = ExecutionRecord(
            id=execution_id,
            timestamp=timestamp,
            project_key=project_key,
            release_name=release_name,
            status=status,
            report_summary=report_summary,
            logs=logs,
            duration_seconds=duration_seconds,
        )

        file_path = self.storage_dir / f"{execution_id}.json"
        with Path(file_path).open("w", encoding="utf-8") as f:
            json.dump(asdict(record), f, indent=2)

        return execution_id

    def list_executions(self) -> list[dict[str, Any]]:
        """List all executions, sorted by timestamp descending.

        Returns:
            List of executions.
        """
        executions = []
        for file_path in self.storage_dir.glob("*.json"):
            try:
                with Path(file_path).open(encoding="utf-8") as f:
                    data = json.load(f)
                    # We only need metadata for the list view
                    executions.append({
                        "id": data["id"],
                        "timestamp": data["timestamp"],
                        "project_key": data["project_key"],
                        "release_name": data["release_name"],
                        "status": data["status"],
                        "duration_seconds": data.get("duration_seconds"),
                    })
            except (json.JSONDecodeError, KeyError):
                continue

        return sorted(executions, key=operator.itemgetter("timestamp"), reverse=True)

    def get_execution(self, execution_id: str) -> dict[str, Any] | None:
        """Get full details of a specific execution.

        Args:
            execution_id: The ID to fetch.

        Returns:
            The execution details or None if not found.
        """
        file_path = self.storage_dir / f"{execution_id}.json"
        if not file_path.exists():
            return None

        try:
            with Path(file_path).open(encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return None

    def delete_execution(self, execution_id: str) -> bool:
        """Delete a specific execution record.

        Args:
            execution_id: The ID to delete.

        Returns:
            True if the file was deleted, False if not found.
        """
        file_path = self.storage_dir / f"{execution_id}.json"
        if file_path.exists():
            file_path.unlink()
            return True
        return False

    def delete_all_executions(self) -> int:
        """Delete all execution records.

        Returns:
            The number of records deleted.
        """
        count = 0
        for file_path in self.storage_dir.glob("*.json"):
            file_path.unlink()
            count += 1
        return count
