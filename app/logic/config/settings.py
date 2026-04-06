"""Type-Safe Config Settings based on Pydantic BaseSettings."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppBaseSettings(BaseSettings):
    """Custom BaseSettings inherited by all app configs."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class CacheConfig(AppBaseSettings):
    """Cache configuration settings."""

    path: Path = Field(default=Path("storage/cache"), alias="CACHE_PATH")
    enable: bool = Field(default=False, alias="ENABLE_CACHE")


class FilesystemConfig(AppBaseSettings):
    """Filesystem configuration settings."""

    path: Path = Field(default=Path("storage/app"), alias="FILESYSTEM_PATH")


class LogConfig(AppBaseSettings):
    """Log configuration settings."""

    path: Path = Field(default=Path("storage/logs"), alias="LOG_PATH")
    level: str = Field(default="info", alias="LOG_LEVEL")


class JiraConfig(AppBaseSettings):
    """Jira configuration settings."""

    base_url: str = Field(alias="JIRA_BASE_URL", default="")
    email: str = Field(alias="JIRA_EMAIL", default="")
    api_key: str = Field(alias="JIRA_API_KEY", default="")


class LdapConfig(AppBaseSettings):
    """LDAP configuration settings."""

    host: str = Field(alias="LDAP_HOST", default="")
    username: str = Field(alias="LDAP_USERNAME", default="")
    password: str = Field(alias="LDAP_PASSWORD", default="")
    domain: str | None = Field(default=None, alias="LDAP_DOMAIN")
    base_dn: str = Field(alias="LDAP_BASE_DN", default="")
    use_ssl: bool = Field(default=False, alias="LDAP_USE_SSL")


class TeamsWorkflowConfig(AppBaseSettings):
    """Teams workflow configuration settings."""

    host: str = Field(alias="TEAMS_WORKFLOW_HOST", default="")
    api_version: str = Field(alias="TEAMS_WORKFLOW_API_VERSION", default="")
    id: str = Field(alias="TEAMS_WORKFLOW_ID", default="")
    signature: str = Field(alias="TEAMS_WORKFLOW_SIGNATURE", default="")


class TeamsConfig(AppBaseSettings):
    """Teams top-level configuration module."""

    send_notifications: bool = Field(alias="TEAMS_SEND_NOTIFICATIONS", default=True)
    workflow: TeamsWorkflowConfig = Field(default_factory=TeamsWorkflowConfig)


class LuccaConfig(AppBaseSettings):
    """Lucca configuration settings."""

    host: str = Field(alias="LUCCA_HOST", default="")
    api_key: str = Field(alias="LUCCA_API_KEY", default="")


class PsrvConfigSettings(AppBaseSettings):
    """PSRV configuration settings."""

    server_url: str = Field(alias="PSRV_SERVER_URL", default="")
    http_port: int = Field(alias="PSRV_HTTP_PORT", default=0)
    agent_port: int = Field(alias="PSRV_AGENT_PORT", default=0)
    websocket_port: int = Field(alias="PSRV_WEBSOCKET_PORT", default=0)
    env: str = Field(alias="PSRV_ENV", default="")
    ssh_private_key: str | None = Field(default=None, alias="PSRV_SSH_PRIVATE_KEY")
    setup: str | None = Field(default=None, alias="PSRV_SETUP")
    artifactory_host: str = Field(alias="PSRV_ARTIFACTORY_HOST", default="")
    packaging_repository: str = Field(alias="PSRV_PACKAGING_REPOSITORY", default="")
    user: str = Field(alias="PSRV_USER", default="")
    password: str = Field(alias="PSRV_PASSWORD", default="")
    open_browser: bool = Field(default=False, alias="PSRV_OPEN_BROWSER")


class DashboardConfig(AppBaseSettings):
    """Dashboard configuration settings."""

    url: str | None = Field(default=None, alias="DASHBOARD_URL")
    help_url: str | None = Field(default=None, alias="DASHBOARD_HELP_URL")


class EntraIdConfig(AppBaseSettings):
    """Microsoft Entra ID (Azure AD) authentication settings."""

    enabled: bool = Field(default=False, alias="ENTRA_ENABLED")
    tenant_id: str = Field(default="", alias="ENTRA_TENANT_ID")
    client_id: str = Field(default="", alias="ENTRA_CLIENT_ID")
    client_secret: str = Field(default="", alias="ENTRA_CLIENT_SECRET")
    readwrite_group_id: str = Field(default="", alias="ENTRA_READWRITE_GROUP_ID")
    read_group_id: str = Field(default="", alias="ENTRA_READ_GROUP_ID")


class RootServicesConfig(AppBaseSettings):
    """Root configuration variables mapped inside services."""

    demo_mode: bool = Field(default=False, alias="DEMO_MODE")


class ServicesConfig:
    """Services top-level configuration module."""

    def __init__(self) -> None:
        """Initialize all sub-services."""
        self.jira = JiraConfig()
        self.ldap = LdapConfig()
        self.teams = TeamsConfig()
        self.lucca = LuccaConfig()
        self.psrv = PsrvConfigSettings()
        self.dashboard = DashboardConfig()
        self.entra = EntraIdConfig()
        self._root = RootServicesConfig()

    @property
    def demo_mode(self) -> bool:
        """Return the global demo mode flag."""
        return self._root.demo_mode


class AppConfig:
    """Top-level application logic configuration."""

    def __init__(self) -> None:
        """Initialize application configuration modules."""
        self.cache = CacheConfig()
        self.filesystem = FilesystemConfig()
        self.log = LogConfig()
        self.services = ServicesConfig()


config = AppConfig()
