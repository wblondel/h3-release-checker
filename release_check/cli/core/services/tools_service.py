"""Tools Service Class."""
import os
import platform
import shutil
import stat
import zipfile
from pathlib import Path
from time import sleep
from typing import Any, Optional

import requests
from packaging.version import parse
from tqdm import tqdm

from ...core.config import config


class ToolsService:
    """This class is responsible for updating the Zulu SDK and the PSRV.

    It fetches the latest version of the tools and downloads it
    if the currently installed version is outdated.
    """
    psrv_latest_build_url = "https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-latest.jar"
    azul_metadata_api_base_url = "https://api.azul.com/metadata/v1"
    azul_zulu_package_metadata_endpoint = "/zulu/packages"

    @classmethod
    def update_psrv(cls) -> Path:
        """Update the PSRV binary to the latest build available.

        Update the PSRV binary by downloading the latest build, storing it in the cache,
        and moving it to the appropriate directory for execution. This method utilizes
        the PSRV latest build URL defined in the class to ensure the most recent version
        is acquired and stored.

        Returns:
            Path: The path to the newly stored PSRV binary.

        Raises:
            Any errors raised during file download or file movement operations.
        """
        tmp_file = cls._download_file(
            cls.psrv_latest_build_url,
            "psrv.jar",
            to_cache=True,
        )

        dst_dir: Path = config.filesystem.path / 'bin' / 'psrv'
        new_file = cls._move_to_storage(tmp_file, dst_dir)

        return new_file

    @classmethod
    def update_java(cls) -> Path:
        """Update the installed version of the Zulu JDK to the latest version available.

        The method verifies the current installed JDK package UUID and compares it with
        the latest available package UUID.

        If they do not match, it proceeds to download, extract, and replace the current
        installation with the newer version.

        The function handles file operations, ensuring the existing files are replaced properly,
        and cleans up temporary files once the process is complete.

        Raises:
            Exception: If no matching JDK package is found for the system.
            ValueError: If the extracted contents of the downloaded archive are not as
                expected (e.g., more than one folder or no folder at all).

        Returns:
            Path: The path to the updated JDK installation directory.
        """
        temp_extract_path: Path = config.cache.path / 'bin' / 'zulu'
        target_folder: Path = config.filesystem.path / 'bin' / 'zulu'

        installed_package_uuid = cls._get_installed_zulu_package_uuid()
        latest_package = cls._fetch_latest_zulu_package()

        if not latest_package:
            raise Exception("No matching JDK found for this system")

        if installed_package_uuid == latest_package["package_uuid"]:
            return target_folder

        file = cls._download_file(
            url=latest_package["download_url"],
            filename="zulu.zip",
            to_cache=True,
        )

        cls._extract_with_progress(file, temp_extract_path)
        file.unlink(missing_ok=True)

        # Move folder in cache to storage
        extracted_contents = list(temp_extract_path.iterdir())
        if len(extracted_contents) != 1 or not extracted_contents[0].is_dir():
            raise ValueError("Expected a single folder in the zip file")

        jdk_folder: Path = extracted_contents[0]

        print(f"Moving content to {target_folder}...")
        for item in jdk_folder.iterdir():
            destination = target_folder / item.name

            # if destination.exists(follow_symlinks=False):
            #     if destination.is_dir(follow_symlinks=False):
            #         shutil.rmtree(destination)
            #     else:
            #         os.remove(destination)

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
                except Exception:
                    sleep(1)
                break

        # I know this is ugly, but on 2025/02/26, Access Denied 5 errors started appearing,
        # and this is the only workaround I found.
        # I suspect MalwareBytes to temporarily lock files.
        while True:
            try:
                shutil.rmtree(temp_extract_path)
            except Exception:
                sleep(1)
            break

        # Update package uuid file
        with open(target_folder / '.package_uuid', 'w') as f:
            f.write(latest_package["package_uuid"])

        return target_folder

    @classmethod
    def _fetch_latest_zulu_package(cls) -> Optional[dict[str, Any]]:
        """Fetch the latest Zulu OpenJDK package metadata based on the host system's configuration and architecture.

        The method dynamically determines the operating system and machine architecture,
        mapping them to the appropriate values supported by Azul's API.

        Queries are made to fetch the latest available Zulu JRE package.

        Returns:
            Optional[dict[str, Any]]: A dictionary containing metadata for the highest
            version of the Zulu package available, or `None` if the host system's
            OS or architecture is incompatible.

        Raises:
            Exception: Raised if no matching JDK package is found based on the
            queried criteria.
        """
        system = platform.system().lower()
        machine = platform.machine().lower()

        is_musl = False
        if system == 'linux':
            try:
                with open('/etc/os-release', 'r') as f:
                    is_musl = 'alpine' in f.read().lower()
            except FileNotFoundError:
                pass

        if is_musl:
            system = "linux-musl"

        os_mapping = {
            "linux": "linux-glibc",
            "linux-musl": "linux-musl",
            "darwin": "macos",
            "windows": "windows"
        }

        arch_mapping = {
            'x86_64': 'x64',
            'amd64': 'x64',
            'i386': 'i686',
            'i686': 'i686',
            'aarch64': 'aarch64',
            'arm64': 'aarch64'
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
            # "crs_supported":"false",
            "latest": "true",
            "distro_version": "17",
            "release_status": "ga",
            "page": 1,
            "page_size": 100,
        }

        r = requests.get(
            url=f"{cls.azul_metadata_api_base_url}/{cls.azul_zulu_package_metadata_endpoint}",
            params=params
        ).json()

        if not r:
            raise Exception("No matching JDK found for this system")

        highest_build = max(r, key=lambda x: parse('.'.join(map(str, x['distro_version']))))

        return highest_build

    @staticmethod
    def _download_file(url: str, filename: str, chunk_size=1024, to_cache=False) -> Path:
        """Download a file from a given URL and saves it to a specified location.

        The file can be cached or directly saved to the filesystem based on the `to_cache` flag.
        The method ensures that the target directory exists before saving the file.
        Progress is displayed during the download.

        Args:
            url: The URL of the file to download.
            filename: The name of the file to save the downloaded content as.
            chunk_size: The size of each chunk to download at a time (in bytes). It defaults to 1024 bytes.
            to_cache: A flag indicating whether to save the file in the cache directory or the default filesystem path.

        Returns:
            Path: A Path object pointing to the downloaded file.
        """
        if to_cache:
            root_path: Path = config.cache.path
        else:
            root_path: Path = config.filesystem.path

        bin_path = root_path / "bin"

        Path(bin_path).mkdir(
            mode=0o760,
            exist_ok=True,
            parents=True,
        )

        filepath = bin_path / filename

        with requests.get(url, stream=True) as response:
            response.raise_for_status()

            total = int(response.headers.get("content-length", 0))

            with open(filepath, "wb") as file, tqdm(desc=filename, total=total, unit="iB", unit_scale=True,
                                                    unit_divisor=1024) as bar:
                for chunk in response.iter_content(chunk_size=10 * chunk_size):
                    size = file.write(chunk)
                    bar.update(size)

        return filepath

    @staticmethod
    def _extract_with_progress(zip_path: Path, extract_path: Path) -> None:
        """Extract a ZIP file while showing a progress bar.

        Args:
            zip_path: Path to the ZIP file
            extract_path: Directory to extract to

        Raises:
            ValueError: If a symlink in the archive points outside the extraction directory
        """
        extract_path = extract_path.resolve()
        extract_path.mkdir(parents=True, exist_ok=True)

        def is_symlink(zip_info: zipfile.ZipInfo) -> bool:
            """Check if a ZipInfo object represents a symlink."""
            return (zip_info.external_attr >> 16) & stat.S_IFLNK == stat.S_IFLNK

        def validate_symlink_target(symlink_path: Path, target: str) -> bool:
            """Validate if a symlink target stays within the extraction directory.

            Args:
                symlink_path: Path where the symlink will be created
                target: The target path the symlink points to

            Returns:
                bool: True if the target is safe, False if it points outside extraction directory
            """
            # Get the directory containing the symlink
            symlink_dir = symlink_path.parent
            # Resolve the target path relative to the symlink's location
            target_path = (symlink_dir / target).resolve()
            # Check if the resolved path is still within the extract directory
            return str(target_path).startswith(str(extract_path))

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # First validate all symlinks
            for file in zip_ref.filelist:
                if is_symlink(file):
                    target = zip_ref.read(file).decode()
                    symlink_path = extract_path / file.filename
                    if not validate_symlink_target(symlink_path, target):
                        raise ValueError(
                            f"Symlink {file.filename} with target {target} would point outside extraction directory"
                        )

            # If we get here, all symlinks are safe
            total_size = sum(file.file_size for file in zip_ref.filelist)

            with tqdm(
                    total=total_size,
                    unit='B',
                    unit_scale=True,
                    desc=f"Extracting {zip_path.name}"
            ) as pbar:
                # Extract each file while updating the progress bar
                for file in zip_ref.filelist:
                    if is_symlink(file):
                        target = zip_ref.read(file).decode()
                        link_path = extract_path / file.filename
                        # Ensure parent directory exists
                        link_path.parent.mkdir(parents=True, exist_ok=True)
                        # Remove existing file/link if it exists
                        if link_path.exists() or link_path.is_symlink():
                            link_path.unlink()
                        # Create the symlink
                        os.symlink(target, link_path)
                    else:
                        zip_ref.extract(file, extract_path)

                        # Get file permissions from external_attr
                        perms = (file.external_attr >> 16) & 0o777

                        if perms:
                            extracted_path = extract_path / file.filename
                            os.chmod(extracted_path, perms)
                            # os.chmod(extracted_path, perms + stat.S_IWRITE)

                    pbar.update(file.file_size)

    @staticmethod
    def _move_to_storage(tmp_file: Path, dst_dir: Path) -> Path:
        """Move a temporary file to a specified destination directory.

        This function takes a temporary file and moves it to a given
        destination directory.
        If the destination directory does not exist, it will be created
        (including all necessary parent directories).
        After moving the file, the function returns the new file's path in
        the destination directory.

        Args:
            tmp_file (Path): The temporary file to be moved
            dst_dir (Path): The destination directory where the file will be moved

        Returns:
            Path: The new file path in the destination directory.
        """
        new_file = dst_dir / tmp_file.name

        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(tmp_file, new_file)

        return new_file

    @staticmethod
    def _get_installed_zulu_package_uuid() -> Optional[str]:
        """Fetch the UUID of the installed Zulu package.

        This function retrieves the UUID of the installed Zulu package by
        checking for a specific file in the Zulu binary directory.
        If the file does not exist or is not readable, it returns `None`.
        Otherwise, it reads and returns the content of the file, which
        represents the package's UUID.

        Returns:
            Optional[str]: The UUID of the installed Zulu package if the file
            exists; otherwise `None`.
        """
        target_folder: Path = config.filesystem.path / 'bin' / 'zulu'
        package_uuid_file = target_folder / '.package_uuid'

        if not package_uuid_file.is_file():
            return None

        version = package_uuid_file.read_text()

        return version
