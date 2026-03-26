"""File for the `tools update` command."""
import click

from release_check.cli.core.exceptions import JDKNotFoundError
from release_check.cli.core.services.tools_service import ToolsService


@click.command(name="update")
@click.argument("names",
                type=click.Choice(["java", "psrv"]),
                nargs=-1,
                )
def update(names: tuple[str, ...]) -> None:
    """Update the given tools."""
    if "java" in names or not names:
        click.echo("Installing Java...")
        try:
            java_folder = ToolsService.update_java()
        except JDKNotFoundError as e:
            click.echo(e)
        else:
            click.echo(f"Java installed to: {java_folder.resolve()}\n")

    if "psrv" in names or not names:
        click.echo("Installing PSRV...")
        psrv_file = ToolsService.update_psrv()
        click.echo(f"PSRV installed to: {psrv_file.resolve()}\n")
