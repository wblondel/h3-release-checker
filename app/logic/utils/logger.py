from typing import Protocol


class ProgressLogger(Protocol):
    def log(self, message: str, nl: bool = True) -> None:
        ...


class ConsoleLogger:
    def log(self, message: str, nl: bool = True) -> None:
        print(message, end="\n" if nl else "", flush=True)
