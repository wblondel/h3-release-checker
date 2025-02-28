"""Initialize the command.debug submodule"""
import click

from .show_config import show_config
from .check_ldap import check_ldap


@click.group(name='debug')
def debug_group():
    """Debug commands."""
    pass


debug_group.add_command(check_ldap)
debug_group.add_command(show_config)