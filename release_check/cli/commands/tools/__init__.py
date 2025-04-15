"""Initialize the command.tools submodule."""
import click

from .start import start
from .stop import stop
from .update import update


@click.group(name='tools')
def tools_group():
    """Tools management commands."""
    pass


tools_group.add_command(update)
tools_group.add_command(start)
tools_group.add_command(stop)
