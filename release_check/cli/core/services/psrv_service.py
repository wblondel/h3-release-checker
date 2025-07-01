"""PSRV Service Class."""
import os
import subprocess
from pathlib import Path
from typing import Optional

import psutil
import requests
from boltons.typeutils import classproperty
from psutil import NoSuchProcess
from requests import RequestException

from ...core.config import config


class PsrvService:
    """Service for interacting with PSRV."""

    def __init__(
            self,
            java_path: Path,
            psrv_path: Path,
            horizon_home_path: Path,
            server_url: str,
            http_port: int,
            agent_port: int,
            websocket_port: int,
            env: str,
            ssh_private_key: str,
            setup: str,
            artifactory_host: str,
            remote_repository: str,
            open_browser: bool,
    ):
        """Initialize the PSRV service."""
        self.java_path = java_path
        self.psrv_path = psrv_path
        self.horizon_home_path = horizon_home_path
        self.process = None
        self.server_url = server_url
        self.http_port = http_port
        self.agent_port = agent_port
        self.websocket_port = websocket_port
        self.env = env
        self.ssh_private_key = ssh_private_key
        self.setup = setup
        self.artifactory_host = artifactory_host
        self.remote_repository = remote_repository
        self.open_browser = open_browser

    def start(self):
        """Start the PSRV."""
        env = os.environ.copy()
        self.horizon_home_path.mkdir(parents=True, exist_ok=True)
        env['HORIZON_HOME'] = str(self.horizon_home_path.resolve())

        java_path_resolved = self.java_path.resolve()
        psrv_path_resolved = self.psrv_path.resolve()

        command = [
            java_path_resolved,
            '-DredirectOutput=false',
            '-Dfile.encoding=UTF-8',
            # '-Ddebug=true',
            '-jar', psrv_path_resolved,
            '-shallowClone', 'true',  # default is true
            '-serverUrl', self.server_url,
            '-httpPort', str(self.http_port),
            '-agentPort', str(self.agent_port),
            '-websocketPort', str(self.websocket_port),
            '-env', self.env,
            '-sshPrivateKey', self.ssh_private_key,
            '-setup', self.setup,
            '-artifactoryHost', self.artifactory_host,
            '-remoteRepository', self.remote_repository,
            '-openBrowser', str(self.open_browser).lower(),
        ]

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            start_new_session=True,
            # creationflags=subprocess.DETACHED_PROCESS,
            env=env,
        )

        self.process = process

    def is_healthy(self):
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
            r = requests.get(self.server_url, timeout=0.2)

            if r.status_code == 200:
                return True
        except RequestException:
            return False

    @property
    def pid(self) -> Optional[int]:
        """Return the process ID of the associated process.

        This property retrieves the PID of the instance's associated process
        if the process attribute is set.
        If no process exists, the property returns None.

        Returns:
            Optional[int]: The process ID of the associated process, or None if
                            no process is assigned.
        """
        instance_pid = None

        if self.process:
            instance_pid = self.process.pid

        return instance_pid

    @classmethod
    def stop(cls, instance=None):
        """Terminate the PSRV process.

        Terminates the PSRV process that corresponds to the specified instance, or terminates
        the PSRV instance whose PID is in the psrv.pid file if no specific instance is provided.

        Cleans up related resources such as the PID file.

        Args:
            instance: Instance of the class, or None to stop the class-level process.
        """
        if instance is None or instance is cls:
            try:
                f_pid = cls.file_pid

                if f_pid is None:
                    return

                p = psutil.Process(f_pid)
                p.terminate()
            except NoSuchProcess as e:
                print(e)
                pass
            finally:
                pid_path: Path = config.filesystem.path / 'data' / 'psrv' / 'server' / 'var' / 'psrv.pid'
                pid_path.unlink(missing_ok=True)
        else:
            if instance.process:
                instance.process.terminate()  # SIGTERM

    @classproperty
    def file_pid(self) -> Optional[int]:
        """Retrieve the process ID (PID) of the PSRV from a specific file path.

        This property checks if the designated PID file exists.
        If the file exists, it reads the PID value from it.
        If the file is not present, it returns None.

        Returns:
            Optional[int]: The PID of the PSRV if the file exists and contains a valid PID;
            otherwise, None.
        """
        pid_path: Path = config.filesystem.path / 'data' / 'psrv' / 'server' / 'var' / 'psrv.pid'

        file_pid = None

        if pid_path.is_file():
            with pid_path.open('r') as f:
                file_pid = int(f.readline().strip())

        return file_pid
