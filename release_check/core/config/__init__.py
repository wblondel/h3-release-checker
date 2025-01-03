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

import importlib
import os

from dotenv import load_dotenv

from ..utils.dotdict import DotDict

load_dotenv()

config = DotDict()

# Autodiscover and import all modules in the config directory
config_dir = os.path.dirname(__file__)
for filename in os.listdir(config_dir):
    if filename.endswith('.py') and filename != '__init__.py':
        module_name = f'.{filename[:-3]}'
        module = importlib.import_module(module_name, package=__package__)
        config[filename[:-3]] = getattr(module, filename[:-3])
