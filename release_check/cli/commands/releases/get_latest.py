"""File for the `releases get-latest` command."""
import click
from click import ClickException
from jira import JIRAError

from release_check.cli.core.config import config
from release_check.cli.core.services.jira_service import get_jira_service


@click.command(name="get-latest")
@click.option("--project-key", "-p", prompt=True, default="ET", help="JIRA Project key")
@click.option("--release-prefix", "-r", prompt=True, default="H3", help="Release prefix")
def get_latest(project_key: str, release_prefix: str) -> None:
    """Get the latest release.

    Raises:
        ClickException: If an error is encountered while communicating with JIRA.
    """
    jira = get_jira_service(
        server_url=config.services.jira.base_url,
        username=config.services.jira.email,
        password=config.services.jira.api_key,
    )

    click.echo(f"\n[PROJECT] {project_key}")

    try:
        next_release = jira.get_next_release(
            project_key,
            starts_with=release_prefix,
        )
    except JIRAError as e:
        raise ClickException(e.text) from e

    red = "\033[0;31;40m"
    green = "\033[0;32;40m"
    reset = "\033[0m"

    release_status = green + "Released" + reset if next_release.released else red + "Unreleased" + reset
    click.echo(f"[LATEST] Name: {next_release.name} | {release_status} | Release Date: {next_release.releaseDate}")
