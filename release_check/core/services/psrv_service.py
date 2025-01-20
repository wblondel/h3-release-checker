import psutil
from boltons.typeutils import classproperty
from psutil import NoSuchProcess

from ...core.config import config
from pathlib import Path
import os
import subprocess
import requests
from requests import RequestException
from ...core.utils.path_helper import get_java_exec_path, get_psrv_jar_path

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

    def start(self):
        """Start the PSRV."""

        env = os.environ.copy()
        self.horizon_home_path.mkdir(parents=True, exist_ok=True)
        env['HORIZON_HOME'] = str(self.horizon_home_path.resolve())

        command = [
            self.java_path.resolve(),
            '-DredirectOutput=false',
            '-jar', self.psrv_path.resolve(),
            # '-shallowClone', 'true', default is true
            '-serverUrl', self.server_url,
            '-httpPort', str(self.http_port),
            '-agentPort', str(self.agent_port),
            '-websocketPort', str(self.websocket_port),
            '-env', self.env,
            '-sshPrivateKey', self.ssh_private_key,
            '-setup', self.setup,
            '-artifactoryHost', self.artifactory_host,
            '-remoteRepository', self.remote_repository,
        ]

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            start_new_session=True,
            creationflags=subprocess.DETACHED_PROCESS,
            env=env,
        )

        self.process = process

    def is_healthy(self):
        try:
            r = requests.get(self.server_url, timeout=0.2)

            if r.status_code == 200:
                return True
        except RequestException:
            return False

    @property
    def pid(self):
        instance_pid = None

        if self.process:
            instance_pid = self.process.pid

        return instance_pid

    @classmethod
    def stop(cls, instance=None):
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
            print("Stop instance")
            if instance.process:
                instance.process.terminate() # SIGTERM

    @classproperty
    def file_pid(self):
        pid_path: Path = config.filesystem.path / 'data' / 'psrv' / 'server' / 'var' / 'psrv.pid'

        file_pid = None

        if pid_path.is_file():
            with pid_path.open('r') as f:
                file_pid = int(f.readline().strip())

        return file_pid