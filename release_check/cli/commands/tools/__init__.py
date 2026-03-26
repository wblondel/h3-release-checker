"""Initialize the command.tools submodule."""
# ruff: noqa: RUF067
import click

from .start import start
from .stop import stop
from .update import update


@click.group(name="tools")
def tools_group() -> None:
    """Tools management commands."""


tools_group.add_command(update)
tools_group.add_command(start)
tools_group.add_command(stop)
