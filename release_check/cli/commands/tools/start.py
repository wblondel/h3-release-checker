"""File for the `tools start` command."""
from time import sleep

import click

from release_check.cli.core.config import config
from release_check.cli.core.services.psrv_service import PsrvService
from release_check.cli.core.utils.path_helper import get_java_exec_path, get_psrv_jar_path


def _start_psrv() -> PsrvService:
    click.echo("Starting the PSRV...")

    psrv_config = config.services.psrv

    psrv = PsrvService(
        java_path=get_java_exec_path(),
        psrv_path=get_psrv_jar_path(),
        horizon_home_path=config.filesystem.path / "data" / "psrv",
        server_url=psrv_config.server_url,
        http_port=psrv_config.http_port,
        agent_port=psrv_config.agent_port,
        websocket_port=psrv_config.websocket_port,
        env=psrv_config.env,
        ssh_private_key=psrv_config.ssh_private_key,
        setup=psrv_config.setup,
        artifactory_host=psrv_config.artifactory_host,
        remote_repository=psrv_config.packaging_repository,
        open_browser=psrv_config.open_browser,
    )

    psrv.start()

    click.echo(f"PSRV started with PID {psrv.pid}.")

    click.echo("Waiting for PSRV good health status...")
    while True:
        if psrv.is_healthy():
            break

        click.echo("PSRV is down. Waiting for 5 seconds...")
        sleep(5)
    click.echo("PSRV health is good!")

    return psrv


@click.command(name="start")
@click.argument("name",
                type=click.Choice(["psrv"]),
                nargs=1,
                )
def start(name: str) -> None:
    """Start the given tool."""
    if "psrv" in name:
        _start_psrv()
