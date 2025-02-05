"""Define third-party services configuration settings from environment variables.

This module loads and configures settings of third-party services from environment
variables, providing default values when environment variables are not set.

Environment Variables:
    OHRIS_USER: Username of the account to use to connect to Ohris.
    OHRIS_PASSWORD: Password of the account to use to connect to Ohris.
    MOODLE_BASE_URL: URL of the Moodle instance to connect to.
    MOODLE_USER: Username of the account to use to connect to Moodle.
    MOODLE_PASSWORD: Password of the account to use to connect to Moodle.
    MOODLE_TOKEN: The token used to access the Moodle web service.
"""

from os import getenv

services = {
    'jira': {
        'base_url': getenv('JIRA_BASE_URL'),
        'email': getenv('JIRA_EMAIL'),
        'api_key': getenv('JIRA_API_KEY'),
    },
    'ldap': {
        'host': getenv('LDAP_HOST'),
        'username': getenv('LDAP_USERNAME'),
        'password': getenv('LDAP_PASSWORD'),
        'base_dn': getenv('LDAP_BASE_DN'),
        'use_ssl': (getenv('LDAP_USE_SSL', 'False').lower() == 'true'),
    },
    'teams': {
        'workflow': {
            'host': getenv('TEAMS_WORKFLOW_HOST'),
            'api_version': getenv('TEAMS_WORKFLOW_API_VERSION'),
            'id': getenv('TEAMS_WORKFLOW_ID'),
            'signature': getenv('TEAMS_WORKFLOW_SIGNATURE'),
        }
    },
    'psrv': {
        'server_url': getenv('PSRV_SERVER_URL'),
        'http_port': getenv('PSRV_HTTP_PORT'),
        'agent_port': getenv('PSRV_AGENT_PORT'),
        'websocket_port': getenv('PSRV_WEBSOCKET_PORT'),
        'env': getenv('PSRV_ENV'),
        'ssh_private_key': getenv('PSRV_SSH_PRIVATE_KEY'),
        'setup': getenv('PSRV_SETUP'),
        'artifactory_host': getenv('PSRV_ARTIFACTORY_HOST'),
        'packaging_repository': getenv('PSRV_PACKAGING_REPOSITORY'),
        'user': getenv('PSRV_USER'),
        'password': getenv('PSRV_PASSWORD'),
    }
}
