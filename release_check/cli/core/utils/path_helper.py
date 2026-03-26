"""Helper functions related to paths."""
import platform
from pathlib import Path

from release_check.cli.core.config import config


def get_java_exec_path() -> Path:
    """Retrieve the file path to the Java executable.

    This function determines the correct Java executable file based on the
    operating system and constructs its path within a predefined directory
    structure.

    Returns:
        Path: The full file path to the Java executable.
    """
    system = platform.system().lower()

    java_exec = "java.exe" if system == "windows" else "java"

    return config.filesystem.path / "bin" / "zulu" / "bin" / java_exec


def get_psrv_jar_path() -> Path:
    """Retrieve the file path to the PSRV jar file.

    This function constructs the file path to the PSRV jar file, located
    in the 'bin/psrv' directory, relative to the base file system path
    defined in the application's configuration.

    Returns:
        Path: The full file path to the 'psrv.jar' file.
    """
    return config.filesystem.path / "bin" / "psrv" / "psrv.jar"
