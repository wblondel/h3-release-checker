"""LDAP Service class."""
import platform
from typing import Optional

from ldap3 import ALL, KERBEROS, SASL, SUBTREE, Connection, Server
from ldap3.utils.conv import escape_filter_chars


class LdapService:
    """Service for interacting with an Active Directory LDAP server."""

    def __init__(
            self,
            server_url: str,
            base_dn: str,
            username: str,
            password: Optional[str] = None,
            domain: Optional[str] = None,
            use_ssl: bool = True
    ):
        """Initialize the LdapService with server details and user credentials."""
        self.server_url = server_url
        self.base_dn = base_dn
        self.username = username
        self.password = password
        self.domain = domain
        self.use_ssl = use_ssl

    def get_users_by_email(self, email_to_search):
        """Perform a search on the Active Directory for the given email address.

        Args:
            email_to_search (str): The email address to search for in the LDAP directory.

        Returns:
            list: A list of dictionaries with user details. Each dictionary contains:
                  - userPrincipalName (str or None)
                  - mail (str or None)
                  - proxyAddresses (list or None)

        Raises:
            ldap3.core.exceptions.LDAPException: If an error occurs during the LDAP operation.
        """
        safe_email = escape_filter_chars(email_to_search)
        search_filter = f"(|(mail={safe_email})(proxyAddresses=smtp:{safe_email})(proxyAddresses=SMTP:{safe_email}))"
        connection = None

        try:
            # Initialize the LDAP server and connection
            server = Server(self.server_url, get_info=ALL, use_ssl=self.use_ssl)

            # Windows authentication using the computer's identity
            connection = Connection(
                server,
                user=f"{self.domain}\\{self.username}",
                authentication=SASL,
                sasl_mechanism=KERBEROS,
                auto_bind=True
            )

            # Perform the search
            connection.search(
                search_base=self.base_dn,
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=["userPrincipalName", "mail", "proxyAddresses"]
            )

            # Compile and return the results
            results = []
            if connection.entries:
                for entry in connection.entries:
                    results.append({
                        "userPrincipalName": entry.userPrincipalName.value if "userPrincipalName" in entry else None,
                        "mail": entry.mail.value if "mail" in entry else None,
                        "proxyAddresses": entry.proxyAddresses.value if "proxyAddresses" in entry else []
                    })

            return results
        finally:
            if connection is not None and connection.bound:
                connection.unbind()

    def check_connection(self):
        server = Server(self.server_url, get_info=ALL, use_ssl=self.use_ssl)
        os_type = platform.system()

        if os_type == "Windows":
            # Windows authentication using the computer's identity
            connection = Connection(
                server,
                user=f"{self.domain}\\{self.username}",
                authentication=SASL,
                sasl_mechanism=KERBEROS,
                auto_bind=True
            )
        elif os_type == "Linux":
            connection = None
            raise Exception("Linux not supported yet")
            # Linux authentication using Kerberos/GSSAPI
            # Requires proper Kerberos configuration

            # Set the KRB5_KTNAME environment variable if using a keytab file
            # os.environ["KRB5_KTNAME"] = "/path/to/your/keytab/file"
            # connection = Connection(
            #     server,
            #     authentication=SASL,
            #     sasl_mechanism=KERBEROS,
            #     sasl_credentials=(True,),  # Use default credentials from ticket cache
            #     auto_bind=True
            # )
        else:
            raise Exception(f"Unsupported operating system: {os_type}")

        return connection
