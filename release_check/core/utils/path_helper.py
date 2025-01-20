import platform
from ...core.config import config
from pathlib import Path

def get_java_exec_path() -> Path:
    system = platform.system().lower()

    java_exec = "java.exe" if system == "windows" else "java"

    return config.filesystem.path / 'bin' / 'zulu' / 'bin' / java_exec

def get_psrv_jar_path() -> Path:
    return config.filesystem.path / 'bin' / 'psrv' / 'psrv.jar'

def get_psrv_cli_jar_path() -> Path:
    return config.filesystem.path / 'bin' / 'psrv' / 'psrv-cli.jar'
