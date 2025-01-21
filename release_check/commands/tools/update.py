import click
from ...core.services.tools_service import ToolsService

@click.command(name="update")
@click.argument('names',
                type=click.Choice(["java", "psrv"]),
                nargs=-1,
                )
@click.option('--dry-run/--no-dry-run', default=False)
def update(names: tuple[str, ...], dry_run: bool):
    """Update the PSRV, its CLI, and Java JDK"""
    if dry_run:
        click.secho("!!! DRY RUN !!!\n", fg="yellow")

    if "psrv" in names or not names:
        psrv_file = ToolsService.update_psrv(dry_run=dry_run)
        click.echo(f"PSRV installed to: {psrv_file.resolve()}\n")

    if "java" in names or not names:
        java_folder = ToolsService.update_java(dry_run=dry_run)
        click.echo(f"Java installed to: {java_folder.resolve()}\n")







