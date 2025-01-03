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
}
