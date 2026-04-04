"""Initialize application configuration from environment and config modules.

This module automatically loads environment variables from .env file and discovers
all configuration files in the config directory. Each discovered file is imported
and added to a global config object using the file name as the key.

The configuration is accessible through a DotDict instance named 'config', which
allows both dictionary and dot notation access to configuration values.

Example:
    After this module is imported, configuration can be accessed as:
        from config import config
        value = config.file_name.setting  # dot notation
        value = config['file_name']['setting']  # dictionary notation
"""

from dotenv import load_dotenv

from app.logic.utils.dotdict import DotDict

from .cache import cache
from .filesystem import filesystem
from .log import log
from .services import services

load_dotenv()  # noqa: RUF067

config = DotDict({  # noqa: RUF067
    "cache": cache,
    "filesystem": filesystem,
    "log": log,
    "services": services,
})
