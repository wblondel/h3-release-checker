"""Logger interfaces and implementations."""

from typing import Protocol


class ProgressLogger(Protocol):
    """Protocol defining the interface for loggers."""

    def log(self, message: str, *, nl: bool = True) -> None:
        """Log a message.

        Args:
            message: The message to log.
            nl: Whether to append a newline.
        """
        ...


class ConsoleLogger:
    """A simple console logger that prints to standard output."""

    def log(self, message: str, *, nl: bool = True) -> None:
        """Log a message to standard output.

        Args:
            message: The message to log.
            nl: Whether to append a newline.
        """
