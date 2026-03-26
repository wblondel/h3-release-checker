"""Initialize the command.releases submodule."""
# ruff: noqa: RUF067
import click

from .check import check
from .get_latest import get_latest


@click.group(name="releases")
def releases_group() -> None:
    """Release management commands."""


releases_group.add_command(check)
releases_group.add_command(get_latest)
