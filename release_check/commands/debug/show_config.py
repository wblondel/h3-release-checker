"""File for the `debug check-ldap` command."""
import click

from ...core.config import config
from pprint import pprint

# TODO: Remove this command, extreme security risk!
@click.command(name="show-config")
def show_config():
    """Show the current configuration."""

    pprint(config)
