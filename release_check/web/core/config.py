"""Module processing."""
import json
from pathlib import Path
from typing import Any

from dotenv import find_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    # Database configuration
    DATABASE_URL: str = "sqlite.db"
    DATABASE_CONNECT_ARGS: str = json.dumps({"check_same_thread": False})

    # Task configuration
    TASK_TTL: int = 60

    # Allow configuration from .env file
    model_config = SettingsConfigDict(
        env_file=find_dotenv(raise_error_if_not_found=True),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_database_connect_args(self) -> dict[str, Any]:
        """Get database connect args.

        Returns:
            dict: The connect arguments.
        """
        try:
            return json.loads(self.DATABASE_CONNECT_ARGS)
        except json.JSONDecodeError:
            return {"check_same_thread": False}

    def get_database_url(self) -> str:
        """Get database url.

        Returns:
            str: The database URL.
        """
        db_path = Path(self.DATABASE_URL).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)

        return f"sqlite:///{db_path}"


settings = Settings()
