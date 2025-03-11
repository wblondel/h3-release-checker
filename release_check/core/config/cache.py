"""Define cache configuration settings from environment variables.

This module loads and configures cache-related settings from environment variables,
providing default values when environment variables are not set.

Environment Variables:
    CACHE_PATH: Path to the cache directory (default: 'storage/cache')
    ENABLE_CACHE: Boolean flag to enable/disable caching (default: 0)
"""

from os import getenv
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

cache = {
    'path': Path(getenv('HRC_CACHE_PATH', 'storage/cache')),
    'enable': int(getenv('HRC_ENABLE_CACHE', 0))
}
