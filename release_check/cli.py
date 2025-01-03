from pathlib import Path

import click

from .commands.releases import releases_group
from .commands.tools import tools_group
from .core.config import config


@click.group()
@click.version_option()
def cli():
    """Amazing CLI to check the status of releases in Jira and PSRV."""

def main():
    _create_directories()

    cli.add_command(tools_group)
    cli.add_command(releases_group)

    cli()

def _create_directories():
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
