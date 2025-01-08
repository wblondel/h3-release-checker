import os
from pathlib import Path
from time import sleep

import click
import requests
from requests import RequestException

from ...core.config import config
import subprocess
import platform

def _start_psrv():
    click.echo("Starting the PSRV...")

    system = platform.system().lower()

    if system == "windows":
        java_exec = "java.exe"
    else:
        java_exec = "java"

    java_path: Path = config.filesystem.path / 'bin' / 'zulu' / 'bin' / java_exec
    psrv_path: Path = config.filesystem.path / 'bin' / 'psrv' / 'psrv.jar'

    env = os.environ.copy()
    horizon_home = config.filesystem.path / 'data' / 'psrv'
    horizon_home.mkdir(parents=True, exist_ok=True)
    env['HORIZON_HOME'] = str(horizon_home.resolve())

    command = [
            java_path.resolve(),
            '-DredirectOutput=false',
            '-jar', psrv_path.resolve(),
            # '-shallowClone', 'true', default is true
            '-serverUrl', 'http://127.0.0.1:39085',
            '-httpPort', '39085',
            '-agentPort', '39086',
            '-websocketPort', '39087',
            '-env', 'DEV',
            '-sshPrivateKey', 'C:\\Users\\wblondel\\.ssh\\id_rsa_gitlab_for_psrv',
            '-setup', 'DEVELOPMENT',
            '-artifactoryHost', 'artifactory.hsoftware.com',
            '-remoteRepository', 'https://gitlab.hsoftware.com/h3-packaging/hmm-packaging.git'
        ]

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.PIPE,
        start_new_session=True,
        creationflags=subprocess.DETACHED_PROCESS,
        env=env,
    )

    click.echo(f"PSRV started with PID {process.pid}.")

    click.echo("Waiting for PSRV good health status...")
    while True:
        try:
            r = requests.get("http://127.0.0.1:39085", timeout=0.2)

            if r.status_code == 200:
                break
        except RequestException:
            click.echo("PSRV is down. Waiting for 5 seconds...")
            sleep(5)

    click.echo("PSRV health is good!")


def _start_psrv_cli():
    click.echo("Starting the PSRV CLI...")


@click.command(name='start')
@click.argument('name',
                type=click.Choice(['psrv', 'psrv-cli']),
                nargs=1
                )
def start(name):
    """Start the PSRV or its CLI"""
    if "psrv-cli" in name:
        _start_psrv_cli()
    elif "psrv" in name:
        _start_psrv()

