import datetime
import json
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.logic.config import config


@dataclass
class ExecutionRecord:
    id: str
    timestamp: str
    project_key: str
    release_name: str
    status: str
    report_summary: dict[str, Any]
    logs: list[str]


class HistoryService:
    def __init__(self, storage_dir: Path | None = None):
        self.storage_dir = storage_dir or (config.filesystem.path / "history")
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def save_execution(
        self,
        project_key: str,
        release_name: str,
        status: str,
        report_summary: dict[str, Any],
        logs: list[str],
        execution_id: str | None = None,
    ) -> str:
        """Save an execution record and return its ID."""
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
        )

        file_path = self.storage_dir / f"{execution_id}.json"
        with Path(file_path).open("w") as f:
            json.dump(asdict(record), f, indent=2)

        return execution_id

    def list_executions(self) -> list[dict[str, Any]]:
        """List all executions, sorted by timestamp descending."""
        executions = []
        for file_path in self.storage_dir.glob("*.json"):
            try:
                with Path(file_path).open() as f:
                    data = json.load(f)
                    # We only need metadata for the list view
                    executions.append({
                        "id": data["id"],
                        "timestamp": data["timestamp"],
                        "project_key": data["project_key"],
                        "release_name": data["release_name"],
                        "status": data["status"],
                    })
            except (json.JSONDecodeError, KeyError):
                continue

        return sorted(executions, key=lambda x: x["timestamp"], reverse=True)

    def get_execution(self, execution_id: str) -> dict[str, Any] | None:
        """Get full details of a specific execution."""
        file_path = self.storage_dir / f"{execution_id}.json"
        if not file_path.exists():
            return None

        try:
            with Path(file_path).open() as f:
                return json.load(f)
        except json.JSONDecodeError:
            return None
