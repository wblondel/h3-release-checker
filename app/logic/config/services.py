"""Define third-party services configuration settings from environment variables.

This module loads and configures settings of third-party services from environment
variables, providing default values when environment variables are not set.

Environment Variables:
    JIRA_BASE_URL: URL of the Jira instance to connect to.
    JIRA_EMAIL: Email address of the account to use to connect to Jira.
    JIRA_API_KEY: API key of the account to use to connect to Jira.
    LDAP_HOST: Hostname of the LDAP server.
    LDAP_USERNAME: Username of the account to use to connect to LDAP.
    LDAP_PASSWORD: Password of the account to use to connect to LDAP.
    LDAP_BASE_DN: Base DN of the LDAP server.
    LDAP_USE_SSL: Boolean flag to enable/disable SSL connection to LDAP.
    TEAMS_WORKFLOW_HOST: Host of the Teams API.
    TEAMS_WORKFLOW_API_VERSION: Teams API version.
    TEAMS_WORKFLOW_ID: ID of the Teams Workflow.
    TEAMS_WORKFLOW_SIGNATURE: Signature of the Teams Workflow.
    LUCCA_HOST: Host of our Lucca instance.
    LUCCA_API_TOKEN: API token to access our Lucca instance.
    PSRV_SERVER_URL: URL of the PSRV instance.
    PSRV_HTTP_PORT: HTTP port of the PSRV instance.
    PSRV_AGENT_PORT: Agent port of the PSRV instance.
    PSRV_WEBSOCKET_PORT: WebSocket port of the PSRV instance.
    PSRV_ENV: Environment of the PSRV instance.
    PSRV_SSH_PRIVATE_KEY: SSH private key to be used by the PSRV instance.
    PSRV_SETUP: Setup of the PSRV instance.
    PSRV_ARTIFACTORY_HOST: Hostname of the Artifactory instance.
    PSRV_PACKAGING_REPOSITORY: URL of the packaging repository.
    PSRV_USER: Username to use to connect to PSRV.
    PSRV_PASSWORD: Password to use to connect to PSRV.
    PSRV_OPEN_BROWSER: Whether the PSRV should open the web browser or not.
"""

from os import getenv

services = {
    "jira": {
        "base_url": getenv("JIRA_BASE_URL"),
        "email": getenv("JIRA_EMAIL"),
        "api_key": getenv("JIRA_API_KEY"),
    },
    "ldap": {
        "host": getenv("LDAP_HOST"),
        "username": getenv("LDAP_USERNAME"),
        "password": getenv("LDAP_PASSWORD"),
        "domain": getenv("LDAP_DOMAIN"),
        "base_dn": getenv("LDAP_BASE_DN"),
        "use_ssl": (getenv("LDAP_USE_SSL", "False").lower() == "true"),
    },
    "teams": {
        "workflow": {
            "host": getenv("TEAMS_WORKFLOW_HOST"),
            "api_version": getenv("TEAMS_WORKFLOW_API_VERSION"),
            "id": getenv("TEAMS_WORKFLOW_ID"),
            "signature": getenv("TEAMS_WORKFLOW_SIGNATURE"),
        },
    },
    "lucca": {
        "host": getenv("LUCCA_HOST"),
        "api_key": getenv("LUCCA_API_KEY"),
    },
    "psrv": {
        "server_url": getenv("PSRV_SERVER_URL"),
        "http_port": getenv("PSRV_HTTP_PORT"),
        "agent_port": getenv("PSRV_AGENT_PORT"),
        "websocket_port": getenv("PSRV_WEBSOCKET_PORT"),
        "env": getenv("PSRV_ENV"),
        "ssh_private_key": getenv("PSRV_SSH_PRIVATE_KEY"),
        "setup": getenv("PSRV_SETUP"),
        "artifactory_host": getenv("PSRV_ARTIFACTORY_HOST"),
        "packaging_repository": getenv("PSRV_PACKAGING_REPOSITORY"),
        "user": getenv("PSRV_USER"),
        "password": getenv("PSRV_PASSWORD"),
        "open_browser": (getenv("PSRV_OPEN_BROWSER", "False").lower() == "true"),
    },
    "dashboard": {
        "url": getenv("DASHBOARD_URL"),
        "help_url": getenv("DASHBOARD_HELP_URL"),
    },
    "demo_mode": (getenv("DEMO_MODE", "False").lower() == "true"),
}
