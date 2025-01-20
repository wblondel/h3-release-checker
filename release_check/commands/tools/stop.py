import click
from ...core.services.psrv_service import PsrvService

def _stop_psrv():
    click.echo(f'Stopping PSRV... ')
    PsrvService.stop()
    click.echo("PSRV stopped.")


@click.command(name='stop')
@click.argument('name',
                type=click.Choice(['psrv']),
                nargs=1
                )
def stop(name):
    """Stop the PSRV"""
    if "psrv" in name:
        _stop_psrv()
