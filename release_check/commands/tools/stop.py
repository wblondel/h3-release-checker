import click

from ...core.services.psrv_service import PsrvService


@click.command(name='stop')
@click.argument('name',
                type=click.Choice(['psrv']),
                nargs=1
                )
def stop(name):
    """Stop the given tool."""
    if "psrv" in name:
        click.echo(f'Stopping PSRV... ')
        PsrvService.stop()
        click.echo("PSRV stopped.")
