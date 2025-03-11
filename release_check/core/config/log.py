"""Define logging configuration settings from environment variables.

This module loads and configures logging-related settings from environment
variables, providing default values when environment variables are not set.

Environment Variables:
    LOG_PATH: Path to the log files directory (default: 'storage/logs')
    LOG_LEVEL: The log level. It can be 'debug', 'info', 'warning', 'error' or 'crit' (default: 'info').
"""

from os import getenv
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

log = {
    'path': Path(getenv('HRC_LOG_PATH', 'storage/logs')),
    'level': getenv('HRC_LOG_LEVEL', 'info'),
}
