"""PSRV Service Class."""

import asyncio
import os
import subprocess  # noqa: S404
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import httpx
import psutil
from httpx import HTTPStatusError, RequestError
from psutil import NoSuchProcess

from app.logic.config import config
from app.logic.services.mock_services import MockPsrvService
from app.logic.utils.file_manager import download_file, move_to_storage
from app.logic.utils.path_helper import get_java_exec_path, get_psrv_jar_path


@dataclass
class PsrvConfig:
    """Configuration for PSRV service."""

    java_path: Path
    psrv_path: Path
    horizon_home_path: Path
    server_url: str
    http_port: int
    agent_port: int
    websocket_port: int
    env: str
    ssh_private_key: str
    setup: str
    artifactory_host: str
    remote_repository: str
    open_browser: bool


class PsrvService:
    """Service for interacting with PSRV."""

    def __init__(self, psrv_config: PsrvConfig) -> None:
        """Initialize the PSRV service."""
        self.psrv_config = psrv_config
        self.process = None

    @classmethod
    def from_config(cls) -> Self:
        """Create a PsrvService instance from the global configuration.

        Returns:
            A PsrvService instance.
        """
        if getattr(config.services, "demo_mode", False):
            return MockPsrvService.from_config()

        psrv_config = config.services.psrv

        return cls(
            PsrvConfig(
                java_path=get_java_exec_path(),
                psrv_path=get_psrv_jar_path(),
                horizon_home_path=config.filesystem.path / "data" / "psrv",
                server_url=psrv_config.server_url,
                http_port=psrv_config.http_port,
                agent_port=psrv_config.agent_port,
                websocket_port=psrv_config.websocket_port,
                env=psrv_config.env,
                ssh_private_key=psrv_config.ssh_private_key,
                setup=psrv_config.setup,
                artifactory_host=psrv_config.artifactory_host,
                remote_repository=psrv_config.packaging_repository,
                open_browser=psrv_config.open_browser,
            )
        )

    def start(self) -> None:
        """Start the PSRV."""
        env = os.environ.copy()
        self.psrv_config.horizon_home_path.mkdir(parents=True, exist_ok=True)
        env["HORIZON_HOME"] = str(self.psrv_config.horizon_home_path.resolve())

        java_path_resolved = self.psrv_config.java_path.resolve()
        psrv_path_resolved = self.psrv_config.psrv_path.resolve()

        command = [
            java_path_resolved,
            "-DredirectOutput=false",
            "-Dfile.encoding=UTF-8",
            # To enable debug mode: -Ddebug=true,
            "-jar",
            psrv_path_resolved,
            "-shallowClone",
            "true",  # default is true
            "-serverUrl",
            self.psrv_config.server_url,
            "-httpPort",
            str(self.psrv_config.http_port),
            "-agentPort",
            str(self.psrv_config.agent_port),
            "-websocketPort",
            str(self.psrv_config.websocket_port),
            "-env",
            self.psrv_config.env,
            "-sshPrivateKey",
            self.psrv_config.ssh_private_key,
            "-setup",
            self.psrv_config.setup,
            "-artifactoryHost",
            self.psrv_config.artifactory_host,
            "-remoteRepository",
            self.psrv_config.remote_repository,
            "-openBrowser",
            str(self.psrv_config.open_browser).lower(),
        ]

        process = subprocess.Popen(  # noqa: S603
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            start_new_session=True,
            env=env,
        )

        self.process = process

    async def login(self) -> httpx.AsyncClient:
        """Login to PSRV and return an authenticated async client.

        Returns:
            The authenticated httpx Async client loop session.
        """
        client = httpx.AsyncClient(timeout=10.0)
        try:
            r = await client.post(
                url=f"{self.psrv_config.server_url}/api/login",
                data={"login": config.services.psrv.user, "password": config.services.psrv.password},
            )
            r.raise_for_status()
        except Exception:
            await client.aclose()
            raise
        return client

    async def reset_repo(self, client: httpx.AsyncClient) -> None:
        """Reset the local repository."""
        r = await client.post(f"{self.psrv_config.server_url}/api/repo/reset/repo")
        r.raise_for_status()

    async def pull_repo(self, client: httpx.AsyncClient) -> None:
        """Pull changes from the remote repository."""
        r = await client.post(f"{self.psrv_config.server_url}/api/repo/pull/repo")
        r.raise_for_status()

    async def push_repo(self, client: httpx.AsyncClient) -> None:
        """Push changes to the remote repository."""
        r = await client.post(f"{self.psrv_config.server_url}/api/repo/push/repo")
        r.raise_for_status()

    async def sync_tickets(self, client: httpx.AsyncClient, distribution: str, release_name: str) -> None:
        """Sync tickets for a given release."""
        r = await client.post(
            url=f"{self.psrv_config.server_url}/api/distribution/release/{distribution}/{release_name}/tickets",
            json=[],
        )
        r.raise_for_status()

    async def get_release_info(self, client: httpx.AsyncClient, distribution: str, release_name: str) -> dict:
        """Get information about a specific release.

        Returns:
            Dictionary containing release information from PSRV.
        """
        r = await client.get(
            f"{self.psrv_config.server_url}/api/distribution/release/{distribution}/{release_name}",
        )
        r.raise_for_status()
        return r.json()

    async def create_dummy_cr(self, client: httpx.AsyncClient, distribution: str, release_name: str) -> dict:
        """Create a dummy change request.

        Returns:
            Dictionary containing the created dummy change request details.
        """
        r = await client.post(
            url=f"{self.psrv_config.server_url}/api/distribution/changeRequest/{distribution}/{release_name}",
            json={"ticketIds": [], "note": "dummy-cr"},
        )
        r.raise_for_status()
        return r.json()

    async def delete_cr(self, client: httpx.AsyncClient, cr_url: str) -> None:
        """Delete a change request."""
        r = await client.delete(f"{self.psrv_config.server_url}{cr_url}")
        r.raise_for_status()

    async def get_repo_info(self, client: httpx.AsyncClient) -> dict:
        """Get repository information.

        Returns:
            Dictionary containing full repository details.
        """
        r = await client.get(f"{self.psrv_config.server_url}/api/repository")
        r.raise_for_status()
        return r.json()

    @staticmethod
    def find_outdated_packages(dummy_cr: dict, psrv_repo: dict) -> list[dict]:
        """Find outdated packages using the dummy CR and repo info.

        Returns:
            List of outdated package dictionaries.
        """
        dummy_cr_package_rules = dummy_cr.get("packageRules", [])
        psrv_repo_packages = psrv_repo.get("packages", [])
        outdated_packages = []

        repo_lookup = {
            pkg["id"]: {"latestVersion": pkg["latestVersion"], "versions": pkg["versions"]}
            for pkg in psrv_repo_packages
        }

        for rule in dummy_cr_package_rules:
            package_id = rule["packageId"]
            if package_id in repo_lookup and rule["version"] != repo_lookup[package_id]["latestVersion"]:
                versions = repo_lookup[package_id]["versions"]
                penultimate = versions[1] if len(versions) > 1 else None
                outdated_packages.append({
                    "packageId": package_id,
                    "version": rule["version"],
                    "latestVersion": repo_lookup[package_id]["latestVersion"],
                    "penultimateVersion": penultimate,
                })
        return outdated_packages

    async def is_healthy(self) -> bool:
        """Check the health status of the PSRV.

        This method attempts to send a GET request to the configured server URL
        with a short timeout to determine if the server is reachable and healthy.
        A server is considered healthy if it responds with an HTTP status code 200
        within the timeout period.
        If the request fails for any reason or does not return a status code 200,
        the server will be considered unhealthy.

        Returns:
            bool: True if the server responds with HTTP status code 200,
                  False otherwise.
        """
        try:
            async with httpx.AsyncClient(timeout=0.2) as client:
                r = await client.get(self.psrv_config.server_url)
                r.raise_for_status()
        except (RequestError, HTTPStatusError):
            return False
        else:
            return True

    async def wait_for_health(
        self,
        timeout_seconds: int = 300,
        check_interval: int = 2,
        logger: Callable[[str], None] | None = None,
    ) -> bool:
        """Wait for the PSRV to become healthy asynchronously.

        Args:
            timeout_seconds: Maximum time to wait in seconds.
            check_interval: Time to wait between checks in seconds.
            logger: Optional callback to log progress (e.g. print or logger.log).

        Returns:
            bool: True if healthy within timeout, False otherwise.
        """
        elapsed = 0
        while elapsed < timeout_seconds:
            if await self.is_healthy():
                return True

            if logger:
                logger(".")

            await asyncio.sleep(check_interval)
            elapsed += check_interval

        return False

    @property
    def pid(self) -> int | None:
        """Return the process ID of the associated process.

        This property retrieves the PID of the instance's associated process
        if the process attribute is set.
        If no process exists, the property returns None.

        Returns:
            int | None: The process ID of the associated process, or None if
                            no process is assigned.
        """
        instance_pid = None

        if self.process:
            instance_pid = self.process.pid

        return instance_pid

    @classmethod
    def stop(cls, instance: subprocess.Popen | None = None) -> None:
        """Terminate the PSRV process.

        Terminates the PSRV process that corresponds to the specified instance, or terminates
        the PSRV instance whose PID is in the psrv.pid file if no specific instance is provided.

        Cleans up related resources such as the PID file.

        Args:
            instance: Instance of the class, or None to stop the class-level process.
        """
        if getattr(config.services, "demo_mode", False):
            return

        if instance is None or instance is cls:
            try:
                f_pid = cls.get_file_pid()

                if f_pid is None:
                    return

                p = psutil.Process(f_pid)
                p.terminate()
            except NoSuchProcess:
                pass
            finally:
                pid_path: Path = config.filesystem.path / "data" / "psrv" / "server" / "var" / "psrv.pid"
                pid_path.unlink(missing_ok=True)
        elif instance.process:
            instance.process.terminate()  # SIGTERM

    @classmethod
    def get_file_pid(cls) -> int | None:
        """Retrieve the process ID (PID) of the PSRV from a specific file path.

        This property checks if the designated PID file exists.
        If the file exists, it reads the PID value from it.
        If the file is not present, it returns None.

        Returns:
            int | None: The PID of the PSRV if the file exists and contains a valid PID;
            otherwise, None.
        """
        pid_path: Path = config.filesystem.path / "data" / "psrv" / "server" / "var" / "psrv.pid"

        file_pid = None

        if pid_path.is_file():
            with pid_path.open("r", encoding="utf-8") as f:
                file_pid = int(f.readline().strip())

        return file_pid

    @classmethod
    def update_psrv(cls, progress_callback: Callable[[float], None] | None = None) -> Path:
        """Update the PSRV binary to the latest build available.

        Update the PSRV binary by downloading the latest build, storing it in the cache,
        and moving it to the appropriate directory for execution. This method utilizes
        the PSRV latest build URL defined in the class to ensure the most recent version
        is acquired and stored.

        Args:
            progress_callback: Optional callback for download progress (0.0 to 1.0).

        Returns:
            Path: The path to the newly stored PSRV binary.

        Raises:
            Any errors raised during file download or file movement operations.
        """
        if getattr(config.services, "demo_mode", False):
            time.sleep(1)
            return Path("/mock/dir/psrv.jar")

        psrv_latest_build_url = "https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-latest.jar"

        tmp_file = download_file(
            psrv_latest_build_url,
            "psrv.jar",
            to_cache=True,
            progress_callback=progress_callback,
        )

        dst_dir: Path = config.filesystem.path / "bin" / "psrv"

        return move_to_storage(tmp_file, dst_dir)
