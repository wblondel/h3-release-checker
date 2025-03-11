"""Define filesystem configuration settings from environment variables.

This module loads and configures filesystem-related settings from environment
variables, providing default values when environment variables are not set.

Environment Variables:
    FILESYSTEM_PATH: Path to the application storage directory
                    (default: 'storage/app')
"""

from os import getenv
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

filesystem = {
    'path': Path(getenv('HRC_FILESYSTEM_PATH', 'storage/app'))
}
