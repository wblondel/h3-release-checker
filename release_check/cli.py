"""CLI entrypoint."""
from pathlib import Path

import click

from release_check.commands.debug import debug_group
from release_check.commands.releases import releases_group
from release_check.commands.tools import tools_group

from release_check.core.config import config


@click.group()
@click.version_option()
def cli():
    """Automated delivery manager CLI."""


def main():
    """Initialize CLI commands and set up the application environment.

    It prepares the necessary directories and adds command groups to the CLI
    interface.

    Raises:
        Any exception raised during directory creation or command registration.
    """
    try:
        _create_directories()
    except Exception as e:
        pass

    cli.add_command(debug_group)
    cli.add_command(releases_group)
    cli.add_command(tools_group)

    cli()


def _create_directories():
    """Create the necessary directories for logging, filesystem, and cache operations.

    This function ensures the required directories exist by creating them with the
    appropriate permissions. It uses the configuration paths defined in the `config` object.

    Each directory is created with permissions allowing the owner to read, write,
    and execute, and the group to read and execute. If the directories already exist,
    the function does nothing.

    Returns:
        None
    """
    Path(config.log.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )

    Path(config.filesystem.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )

    Path(config.cache.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )
