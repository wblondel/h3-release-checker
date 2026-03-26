"""Module processing."""
import io
import secrets
import sys
import typing
import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlmodel import Session, select

from release_check.cli.cli import cli
from release_check.web.api.v1.models import Task, TaskCreate
from release_check.web.db.database import engine
from release_check.web.deps import SessionDep


class TaskDatabaseStream(io.StringIO):
    """Custom stream that writes to the database in real-time."""

    def __init__(self, session: Session, task_id: uuid.UUID, *, is_error: bool = False) -> None:
        """Initialize the custom stream."""
        super().__init__()
        self.session = session
        self.task_id = task_id
        self.is_error = is_error

    def write(self, text: str | bytes) -> int:
        """Append text to the task's output or error fields.

        Returns:
            The number of characters successfully written.
        """
        if not text:
            return 0

        # Ensure text is a string (decode if necessary)
        if isinstance(text, bytes):
            text = text.decode("utf-8", errors="replace")

        statement = select(Task).where(Task.id == self.task_id)
        results = self.session.exec(statement)
        task = results.one()

        if self.is_error:
            # We merge stderr into output to keep chronological order
            task.output = (task.output or "") + text
        else:
            task.output = (task.output or "") + text
            if "installed" in text:
                task.progress += 30
            elif "is down. Waiting for" in text:
                task.progress += 1
            else:
                task.progress = min(task.progress + secrets.randbelow(3) + 1, 90)

        self.session.add(task)
        self.session.commit()

        return super().write(text)


tasks_router = APIRouter(
    prefix="/tasks",
    tags=["tasks"],
    responses={404: {"description": "Not found"}},
)


@tasks_router.get("/latest")
async def show_latest(session: SessionDep) -> dict[str, typing.Any]:
    """Show the status of the latest background task.

    Returns:
        dict: The task status information.

    Raises:
        HTTPException: If the task is not found.
    """
    statement = select(Task).order_by(Task.created_at.desc())
    task = session.exec(statement).first()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": task.id,
        "status": task.status,
        "progress": task.progress,
        "output": task.output,
        "error": task.error,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


@tasks_router.post("/latest/stop")
async def stop(session: SessionDep, background_tasks: BackgroundTasks) -> None:
    """Stop the latest background task.

    Raises:
        HTTPException: If the task is not found.
    """
    stmt = select(Task).where(Task.status != "completed").order_by(Task.created_at.desc())
    task = session.exec(stmt).first()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    background_tasks.tasks.remove(task)


@tasks_router.get("/{task_id}")
async def show(task_id: uuid.UUID, session: SessionDep) -> dict[str, typing.Any]:
    """Show the status of a background task.

    Returns:
        dict: The task status information.

    Raises:
        HTTPException: If the task is not found.
    """
    task = session.get(Task, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": task.id,
        "status": task.status,
        "progress": task.progress,
        "output": task.output,
        "error": task.error,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


@tasks_router.post("/")
async def store(
        task: TaskCreate,
        session: SessionDep,
        background_tasks: BackgroundTasks,
) -> dict[str, typing.Any]:
    """Execute a Click command within a subgroup in the background.

    Returns:
        dict: The created task ID and status.

    Raises:
        HTTPException: If a task is already running.
    """
    # First, we check if we already have a running task
    statement = select(Task).where(Task.status != "completed").where(Task.status != "cancelled")

    has_running_task = check_if_exists(session, statement)

    if has_running_task:
        first_running_task = session.exec(statement).first()
        raise HTTPException(status_code=409, detail=f"A task is already running: {first_running_task.id}")

    t = Task(status="created")
    session.add(t)
    session.commit()
    session.refresh(t)

    background_tasks.add_task(_run_click_command, t.id, task.group, task.command, task.args)

    return {
        "task_id": t.id,
        "status": t.status,
    }


def check_if_exists(session: SessionDep, statement: typing.Any) -> bool:  # noqa: ANN401
    """Check if task exists in the db.

    Returns:
        bool: True if exists, else False.
    """
    result = session.exec(statement).first()

    return result is not None


def _run_click_command(
        task_id: uuid.UUID,
        group: str,
        command: str,
        args: list[str],
) -> None:
    """Run Click subgroup command and capture output in real time."""
    with Session(engine) as session:
        # Get the task and set its status to running
        statement = select(Task).where(Task.id == task_id)
        results = session.exec(statement)
        task = results.one()
        task.status = "running"
        task.progress = 0
        session.add(task)
        session.commit()

        # Create custom output streams
        stdout_stream = TaskDatabaseStream(session, task_id, is_error=False)
        stderr_stream = TaskDatabaseStream(session, task_id, is_error=True)

        # Backup original stdout and stderr
        original_stdout, original_stderr = sys.stdout, sys.stderr

        try:
            # Redirect stdout and stderr
            sys.stdout, sys.stderr = stdout_stream, stderr_stream

            # Run Click command
            cli.main([group, command, *args], prog_name="cli", standalone_mode=False)
        except Exception as e:  # noqa: BLE001
            # TODO(wblondel): fix this. It does not work. Exception are not written on the web output.  # noqa: FIX002, TD003, E501
            stderr_stream.write(str(e) + "\n")
        finally:
            # restore original stdout and stderr
            sys.stdout, sys.stderr = original_stdout, original_stderr

            # mark task as completed
            task.status = "completed"
            task.progress = 100
            session.add(task)
            session.commit()
            session.refresh(task)
