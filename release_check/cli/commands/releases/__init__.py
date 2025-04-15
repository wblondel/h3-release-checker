"""Initialize the command.releases submodule."""
import click

from .check import check
from .get_latest import get_latest


@click.group(name='releases')
def releases_group():
    """Release management commands."""
    pass


releases_group.add_command(check)
releases_group.add_command(get_latest)
