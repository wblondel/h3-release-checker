"""File for the `debug check-ldap` command."""
import click

from ...core.config import config
from ...core.services.ldap_service import LdapService


@click.command(name="check-ldap")
def check_ldap():
    """Check if we can connect to LDAP."""

    ldap = LdapService(
        server_url=config.services.ldap.host,
        base_dn=config.services.ldap.base_dn,
        use_ssl=config.services.ldap.use_ssl,
    )

    status = ldap.check_connection()

    click.echo(f"LDAP connection status: {status}")
