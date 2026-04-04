"""Java Service Class."""

import contextlib
import platform
import shutil
from collections.abc import Callable
from pathlib import Path
from time import sleep
from typing import Any

import requests
from packaging.version import parse

from app.logic.config import config
from app.logic.exceptions import JDKNotFoundError
from app.logic.utils.file_manager import download_file, extract_with_progress


class JavaService:
    """This class is responsible for updating the Zulu SDK.

    It fetches the latest version of the tools and downloads it
    if the currently installed version is outdated.
    """

    azul_metadata_api_base_url = "https://api.azul.com/metadata/v1"
    azul_zulu_package_metadata_endpoint = "/zulu/packages"

    @classmethod
    def update_java(cls, progress_callback: Callable[[float], None] | None = None) -> Path:
        """Update the installed version of the Zulu JDK to the latest version available.

        The method verifies the current installed JDK package UUID and compares it with
        the latest available package UUID.

        If they do not match, it proceeds to download, extract, and replace the current
        installation with the newer version.

        The function handles file operations, ensuring the existing files are replaced properly,
        and cleans up temporary files once the process is complete.

        Args:
            progress_callback: Optional callback for progress (0.0 to 1.0).

        Returns:
            Path: The path to the updated JDK installation directory.

        Raises:
            JDKNotFoundError: If no matching JDK package is found for the system.
        """
        if getattr(config.services, "demo_mode", False):
            if progress_callback:
                for i in range(1, 101):
                    progress_callback(i / 100)
                    sleep(0.01)
            return Path("/mock/dir/zulu17")

        temp_extract_path: Path = config.cache.path / "bin" / "zulu"
        target_folder: Path = config.filesystem.path / "bin" / "zulu"

        installed_package_uuid = cls._get_installed_zulu_package_uuid()
        latest_package = cls._fetch_latest_zulu_package()

        if not latest_package:
            msg = "No matching JDK found for this system."
            raise JDKNotFoundError(msg)

        if installed_package_uuid == latest_package["package_uuid"]:
            if progress_callback:
                progress_callback(1.0)
            return target_folder

        cls._install_java(latest_package, temp_extract_path, target_folder, progress_callback)

        # Update package uuid file
        Path(target_folder / ".package_uuid").write_text(latest_package["package_uuid"], encoding="utf-8")

        return target_folder

    @classmethod
    def _install_java(  # noqa: C901
        cls,
        latest_package: dict[str, Any],
        temp_extract_path: Path,
        target_folder: Path,
        progress_callback: Callable[[float], None] | None = None,
    ) -> None:
        """Download and install the Java package.

        Raises:
            ValueError: If the extracted contents of the downloaded archive are not as
                expected (e.g., more than one folder or no folder at all).
        """
        # Split progress: 50% download, 50% extract

        def download_progress(p: float) -> None:
            if progress_callback:
                progress_callback(p * 0.5)

        file = download_file(
            url=latest_package["download_url"],
            filename="zulu.zip",
            to_cache=True,
            progress_callback=download_progress,
        )

        def extract_progress(p: float) -> None:
            if progress_callback:
                progress_callback(0.5 + (p * 0.5))

        extract_with_progress(file, temp_extract_path, progress_callback=extract_progress)
        file.unlink(missing_ok=True)

        # Move folder in cache to storage
        extracted_contents = list(temp_extract_path.iterdir())
        if len(extracted_contents) != 1 or not extracted_contents[0].is_dir():
            msg = "Expected a single folder in the zip file"
            raise ValueError(msg)

        jdk_folder: Path = extracted_contents[0]

        for item in jdk_folder.iterdir():
            destination = target_folder / item.name

            if destination.exists():
                if destination.is_dir() and not destination.is_symlink():
                    shutil.rmtree(destination)
                else:
                    destination.unlink()

            # I know this is ugly, but on 2025/02/26, Access Denied 5 errors started appearing,
            # and this is the only workaround I found.
            # I suspect MalwareBytes to temporarily lock files.
            while True:
                try:
                    shutil.move(item, destination)
                except OSError:
                    sleep(1)
                break

        # I know this is ugly, but on 2025/02/26, Access Denied 5 errors started appearing,
        # and this is the only workaround I found.
        # I suspect MalwareBytes to temporarily lock files.
        while True:
            try:
                shutil.rmtree(temp_extract_path)
            except OSError:
                sleep(1)
            break

        if progress_callback:
            progress_callback(1.0)

    @classmethod
    def _fetch_latest_zulu_package(cls) -> dict[str, Any] | None:
        """Fetch the latest Zulu OpenJDK package metadata based on the host system's configuration and architecture.

        The method dynamically determines the operating system and machine architecture,
        mapping them to the appropriate values supported by Azul's API.

        Queries are made to fetch the latest available Zulu JRE package.

        Returns:
            dict[str, Any] | None: A dictionary containing metadata for the highest
            version of the Zulu package available, or `None` if the host system's
            OS or architecture is incompatible.

        Raises:
            JDKNotFoundError: Raised if no matching JDK package is found based on the
            queried criteria.
        """
        system = platform.system().lower()
        machine = platform.machine().lower()

        is_musl = False
        if system == "linux":
            with contextlib.suppress(FileNotFoundError):
                is_musl = "alpine" in Path("/etc/os-release").read_text(encoding="utf-8").lower()

        if is_musl:
            system = "linux-musl"

        os_mapping = {
            "linux": "linux-glibc",
            "linux-musl": "linux-musl",
            "darwin": "macos",
            "windows": "windows",
        }

        arch_mapping = {
            "x86_64": "x64",
            "amd64": "x64",
            "i386": "i686",
            "i686": "i686",
            "aarch64": "aarch64",
            "arm64": "aarch64",
        }

        os_key = os_mapping.get(system)
        if not os_key:
            return None

        arch_key = arch_mapping.get(machine)
        if not arch_key:
            return None

        params = {
            "java_version": "17",
            # 'macos', 'windows', 'linux', 'linux-musl', 'linux-glibc', 'qnx', 'solaris', 'aix'
            "os": os_key,
            # 'x86', 'x64', 'amd64', 'i686', 'arm', 'aarch64', 'aarch32', 'ppc',
            # 'ppc32', 'ppc64', 'sparc32','sparcv9', 'sparcv9-64'
            "arch": arch_key,
            # 'deb', 'rpm', 'dmg', 'tar.gz', 'zip', 'cab', 'msi'
            "archive_type": "zip",
            # 'jdk', 'jre'
            "java_package_type": "jre",
            "javafx_bundled": "false",
            "crac_supported": "false",
            "latest": "true",
            "distro_version": "17",
            "release_status": "ga",
            "page": 1,
            "page_size": 100,
        }

        r = requests.get(
            url=f"{cls.azul_metadata_api_base_url}/{cls.azul_zulu_package_metadata_endpoint}",
            params=params,
            timeout=30,
        ).json()

        if not r:
            msg = f"No matching JDK found for this system: {os_key} {arch_key}"
            raise JDKNotFoundError(msg)

        return max(r, key=lambda x: parse(".".join(map(str, x["distro_version"]))))

    @staticmethod
    def _get_installed_zulu_package_uuid() -> str | None:
        """Fetch the UUID of the installed Zulu package.

        This function retrieves the UUID of the installed Zulu package by
        checking for a specific file in the Zulu binary directory.
        If the file does not exist or is not readable, it returns `None`.
        Otherwise, it reads and returns the content of the file, which
        represents the package's UUID.

        Returns:
            str | None: The UUID of the installed Zulu package if the file
            exists; otherwise `None`.
        """
        target_folder: Path = config.filesystem.path / "bin" / "zulu"
        package_uuid_file = target_folder / ".package_uuid"

        if not package_uuid_file.is_file():
            return None

        return package_uuid_file.read_text()
