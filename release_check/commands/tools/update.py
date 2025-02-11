"""File for the `tools update` command."""
import click

from ...core.services.tools_service import ToolsService


@click.command(name="update")
@click.argument('names',
                type=click.Choice(["java", "psrv"]),
                nargs=-1,
                )
def update(names: tuple[str, ...]):
    """Update the given tools."""
    if "psrv" in names or not names:
        psrv_file = ToolsService.update_psrv()
        click.echo(f"PSRV installed to: {psrv_file.resolve()}\n")

    if "java" in names or not names:
        java_folder = ToolsService.update_java()
        click.echo(f"Java installed to: {java_folder.resolve()}\n")
