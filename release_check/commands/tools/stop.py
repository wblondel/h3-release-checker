import click
import psutil
from click import ClickException

from ...core.config import config
from pathlib import Path

def _get_psrv_pid() -> int:
    pid_path: Path = config.filesystem.path / 'data' / 'psrv' / 'server' / 'var' / 'psrv.pid'

    if not pid_path.is_file():
        raise ClickException(f"psrv.pid file not found: {pid_path}.\nPSRV doesn't seem to be running.")

    with pid_path.open('r') as f:
        pid = int(f.readline().strip())

    return pid

def _stop_psrv():
    psrv_pid = _get_psrv_pid()

    click.echo(f'Stopping PSRV [PID {psrv_pid}]... ')
    p = psutil.Process(psrv_pid)
    p.terminate()
    click.echo('PSRV stopped.')

    click.echo(f'Deleting PSRV PID file...')
    pid_path: Path = config.filesystem.path / 'data' / 'psrv' / 'server' / 'var' / 'psrv.pid'
    pid_path.unlink(missing_ok=True)
    click.echo('PSRV PID file deleted.')



@click.command(name='stop')
@click.argument('name',
                type=click.Choice(['psrv']),
                nargs=1
                )
def stop(name):
    """Stop the PSRV"""
    if "psrv" in name:
        _stop_psrv()
