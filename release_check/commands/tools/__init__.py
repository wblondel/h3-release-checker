import click
from .update import update

@click.group(name='tools')
def tools_group():
    """Tools management commands."""
    pass

tools_group.add_command(update)