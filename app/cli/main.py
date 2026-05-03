"""Typer CLI application."""

import asyncio
from typing import Annotated

import typer
from jira import JIRAError
from rich.console import Console

from app.logic.config import config
from app.logic.exceptions import JDKNotFoundError
from app.logic.release_checker import ReleaseChecker, ReleaseCheckerConfig
from app.logic.services.java import JavaService
from app.logic.services.jira import get_jira_service
from app.logic.services.psrv import PsrvService

app = typer.Typer(help="Automated delivery manager CLI.")
releases_app = typer.Typer(help="Release management commands.")
tools_app = typer.Typer(help="Tools management commands.")

app.add_typer(releases_app, name="releases")
app.add_typer(tools_app, name="tools")

console = Console()


class TyperLogger:
    """A logger implementation that uses Rich's Console for CLI output."""

    @staticmethod
    def log(message: str, nl: bool = True) -> None:
        """Log a message to the console.

        Args:
            message: The message to log.
            nl: Whether to append a newline after the message.
        """
        console.print(message, end="\n" if nl else "")


@releases_app.command()
def check(
    project_key: Annotated[
        str,
        typer.Option("--project-key", "-p", help="Project key"),
    ] = "ET",
    release_prefix: Annotated[
        str,
        typer.Option("--release-prefix", "-r", help="Release prefix"),
    ] = "H3",
    release: Annotated[
        str | None,
        typer.Option(
            help=("Release to check. If none is provided, the latest will be determined automatically."),
        ),
    ] = None,
    stop_psrv: Annotated[
        bool,
        typer.Option(
            "--stop-psrv/--no-stop-psrv",
            help="Stop the PSRV after checks are done.",
        ),
    ] = True,
    start_psrv: Annotated[
        bool,
        typer.Option(
            "--start-psrv/--no-start-psrv",
            help="Start the PSRV before doing the checks.",
        ),
    ] = True,
    hard_reset_repo: Annotated[
        bool,
        typer.Option(
            "--hard-reset-repo/--no-hard-reset-repo",
            help="Hard reset the repo before doing the checks.",
        ),
    ] = True,
    update_tools: Annotated[
        bool,
        typer.Option(
            "--update-tools/--no-update-tools",
            help="Update the tools before doing the checks.",
        ),
    ] = True,
    resync_tickets: Annotated[
        bool,
        typer.Option(
            "--resync-tickets/--no-resync-tickets",
            help="Resync all tickets before doing the checks.",
        ),
    ] = True,
    push_commit: Annotated[
        bool,
        typer.Option(
            "--push-commit/--no-push-commit",
            help="Push the 'Refresh tickets' commit after synchronization.",
        ),
    ] = False,
    reply_to_message_id: Annotated[
        str,
        typer.Option(help="ID of the Teams Channel Message ID to reply to."),
    ] = "",
    show_done_each_step: Annotated[  # noqa: ARG001
        bool,
        typer.Option(
            "--show-done-each-step/--no-show-done-each-step",
            help="On each step, write 'Done!' at the end of line when done.",
        ),
    ] = False,
) -> None:
    """Check release.

    Raises:
        typer.Exit: If an error occurs during the release check.
    """
    logger = TyperLogger()

    checker = ReleaseChecker(
        checker_config=ReleaseCheckerConfig(
            project_key=project_key,
            release_prefix=release_prefix,
            release=release,
            stop_psrv=stop_psrv,
            start_psrv=start_psrv,
            hard_reset_repo=hard_reset_repo,
            update_tools=update_tools,
            resync_tickets=resync_tickets,
            push_commit=push_commit,
            reply_to_message_id=reply_to_message_id,
            logger=logger,
        )
    )

    try:
        report = asyncio.run(checker.check_async())
        console.print(report)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1) from e


@releases_app.command("get-latest")
def get_latest(
    project_key: Annotated[str, typer.Option("--project-key", "-p", prompt=True, help="JIRA Project key")] = "ET",
    release_prefix: Annotated[str, typer.Option("--release-prefix", "-r", prompt=True, help="Release prefix")] = "H3",
) -> None:
    """Get the latest release.

    Raises:
        typer.Exit: If a Jira error occurs.
    """
    try:
        jira = get_jira_service(
            server_url=config.services.jira.base_url,
            username=config.services.jira.email,
            password=config.services.jira.api_key,
        )

        console.print(f"\n[bold blue][PROJECT][/bold blue] {project_key}")

        next_release = jira.get_next_release(
            project_key=project_key,
            starts_with=release_prefix,
        )

        if not next_release:
            console.print("[yellow]No release found.[/yellow]")
            return

        release_status = "[green]Released[/green]" if next_release.released else "[red]Unreleased[/red]"
        release_date = getattr(next_release, "releaseDate", "No release date")
        console.print(
            f"[bold blue][LATEST][/bold blue] Name: {next_release.name} "
            f"| {release_status} "
            f"| Release Date: {release_date}",
        )

    except JIRAError as e:
        console.print(f"[bold red]Jira Error:[/bold red] {e.text}")
        raise typer.Exit(code=1) from e
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1) from e


@tools_app.command("start")
def start_tool(
    name: Annotated[str, typer.Argument(help="Tool to start", show_choices=True)] = "psrv",
) -> None:
    """Start the given tool.

    Raises:
        typer.Exit: If the tool fails to start or is unknown.
    """
    if name == "psrv":
        console.print("Starting the PSRV...")

        psrv = PsrvService.from_config()

        psrv.start()
        console.print(f"PSRV started with PID {psrv.pid}.")

        console.print("Waiting for PSRV good health status...", end="")
        if asyncio.run(psrv.wait_for_health(logger=lambda msg: console.print(msg, end=""))):
            console.print("\n[green]PSRV health is good![/green]")
        else:
            console.print("\n[red]PSRV failed to start (timeout).[/red]")
            raise typer.Exit(code=1)
    else:
        console.print(f"[red]Unknown tool: {name}[/red]")
        raise typer.Exit(code=1)


@tools_app.command("stop")
def stop_tool(
    name: Annotated[str, typer.Argument(help="Tool to stop", show_choices=True)] = "psrv",
) -> None:
    """Stop the given tool.

    Raises:
        typer.Exit: If the tool is unknown.
    """
    if name == "psrv":
        console.print("Stopping PSRV... ", end="")
        PsrvService.stop()
        console.print("[green]PSRV stopped.[/green]")
    else:
        console.print(f"[red]Unknown tool: {name}[/red]")
        raise typer.Exit(code=1)


@tools_app.command("update")
def update_tool(
    names: Annotated[list[str] | None, typer.Argument(help="Tools to update")] = None,
) -> None:
    """Update the given tools."""
    if not names:
        names = ["java", "psrv"]

    if "java" in names:
        console.print("Installing Java...")
        try:
            java_folder = JavaService.update_java()
            console.print(f"Java installed to: {java_folder.resolve()}\n")
        except JDKNotFoundError as e:
            console.print(f"[red]{e}[/red]")
        except Exception as e:  # noqa: BLE001
            console.print(f"[red]Error updating Java: {e}[/red]")

    if "psrv" in names:
        console.print("Installing PSRV...")
        try:
            psrv_path = PsrvService.update_psrv()
            console.print(f"PSRV installed to: {psrv_path.resolve()}\n")
        except Exception as e:  # noqa: BLE001
            console.print(f"[red]Error updating PSRV: {e}[/red]")


if __name__ == "__main__":
    app()
