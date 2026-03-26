"""File for the `tools stop` command."""
import click

from release_check.cli.core.services.psrv_service import PsrvService


@click.command(name="stop")
@click.argument("name",
                type=click.Choice(["psrv"]),
                nargs=1,
                )
def stop(name: str) -> None:
    """Stop the given tool."""
    if "psrv" in name:
        click.echo("Stopping PSRV... ")
        PsrvService.stop()
        click.echo("PSRV stopped.")
