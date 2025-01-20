

from time import sleep

import click

from ...core.config import config
from ...core.services.psrv_service import PsrvService
from ...core.utils.path_helper import get_java_exec_path, get_psrv_jar_path


def _start_psrv() -> PsrvService:
    click.echo("Starting the PSRV...")

    psrv = PsrvService(
        java_path=get_java_exec_path(),
        psrv_path=get_psrv_jar_path(),
        horizon_home_path=config.filesystem.path / 'data' / 'psrv',
        server_url="http://127.0.0.1:39085",
        http_port=39085,
        agent_port=39086,
        websocket_port=39087,
        env="DEV",
        ssh_private_key='C:\\Users\\wblondel\\.ssh\\id_rsa_gitlab_for_psrv',
        setup="DEVELOPMENT",
        artifactory_host="artifactory.hsoftware.com",
        remote_repository="https://gitlab.hsoftware.com/h3-packaging/hmm-packaging.git"
    )

    psrv.start()

    click.echo(f"PSRV started with PID {psrv.pid}.")

    click.echo("Waiting for PSRV good health status...")
    while True:
        if psrv.is_healthy():
            break
        else:
            click.echo("PSRV is down. Waiting for 5 seconds...")
            sleep(5)
    click.echo("PSRV health is good!")

    return psrv


@click.command(name='start')
@click.argument('name',
                type=click.Choice(['psrv']),
                nargs=1
                )
def start(name):
    """Start the chosen tool."""
    if "psrv" in name:
        _start_psrv()
