import os
import platform
import shutil
import zipfile
from pathlib import Path
from typing import Any, Optional

import requests
from tqdm import tqdm

from ...core.config import config


class ToolsService:
    """
    This class is responsible for updating the Zulu SDK and the PSRV.
    It fetches the latest version of the tools and downloads it
    if the currently installed version is outdated.
    """
    psrv_latest_build_url = "https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-dev-latest.jar"
    azul_metadata_api_base_url = "https://api.azul.com/metadata/v1"
    azul_zulu_package_metadata_endpoint = "/zulu/packages"

    @classmethod
    def update_psrv(cls, dry_run: bool = False) -> Path:
        tmp_file = cls._download_file(
            cls.psrv_latest_build_url,
            "psrv.jar",
            to_cache=True,
            dry_run=dry_run,
        )

        dst_dir: Path = config.filesystem.path / 'bin' / 'psrv'
        new_file = cls._move_to_storage(tmp_file, dst_dir, dry_run)

        return new_file

    @classmethod
    def update_java(cls, dry_run: bool = False) -> Path:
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
            dry_run=dry_run,
        )

        if not dry_run:
            cls._extract_with_progress(file, temp_extract_path)
            file.unlink(missing_ok=True)

            # Move folder in cache to storage
            extracted_contents = list(temp_extract_path.iterdir())
            if len(extracted_contents) != 1 or not extracted_contents[0].is_dir():
                raise ValueError("Expected a single folder in the zip file")

            jdk_folder = extracted_contents[0]

            print(f"Moving content to {target_folder}...")
            for item in jdk_folder.iterdir():
                destination = target_folder / item.name

                if destination.exists():
                    if destination.is_dir():
                        shutil.rmtree(destination)
                    else:
                        os.remove(destination)

                shutil.move(item, destination)

            shutil.rmtree(temp_extract_path)

            # Update package uuid file
            with open(target_folder / '.package_uuid', 'w') as f:
                f.write(latest_package["package_uuid"])

        return target_folder

    @classmethod
    def _fetch_latest_zulu_package(cls) -> Optional[dict[str, Any]]:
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
            "os": os_key,  # 'macos', 'windows', 'linux', 'linux-musl', 'linux-glibc', 'qnx', 'solaris', 'aix'
            "arch": arch_key,
            # 'x86', 'x64', 'amd64', 'i686', 'arm', 'aarch64', 'aarch32', 'ppc', 'ppc32', 'ppc64', 'sparc32', 'sparcv9', 'sparcv9-64'
            "archive_type": "zip",  # 'deb', 'rpm', 'dmg', 'tar.gz', 'zip', 'cab', 'msi'
            "java_package_type": "jre",  # 'jdk', 'jre'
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

        highest_build = max(r, key=lambda x: x['openjdk_build_number'])

        return highest_build

    @staticmethod
    def _download_file(url: str, filename: str, chunk_size=1024, to_cache=False, dry_run: bool = False) -> Path:
        if to_cache:
            root_path: Path = config.cache.path
        else:
            root_path: Path = config.filesystem.path

        bin_path = root_path / "bin"

        if not dry_run:
            Path(bin_path).mkdir(
                mode=0o760,
                exist_ok=True,
                parents=True,
            )

        filepath = bin_path / filename

        if not dry_run:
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
        """
        extract_path.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            total_size = sum(file.file_size for file in zip_ref.filelist)

            with tqdm(
                    total=total_size,
                    unit='B',
                    unit_scale=True,
                    desc=f"Extracting {os.path.basename(zip_path)}"
            ) as pbar:
                # Extract each file while updating the progress bar
                for file in zip_ref.filelist:
                    zip_ref.extract(file, extract_path)
                    pbar.update(file.file_size)

    @staticmethod
    def _move_to_storage(tmp_file: Path, dst_dir: Path, dry_run: bool = False) -> Path:
        new_file = dst_dir / tmp_file.name

        if not dry_run:
            dst_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(tmp_file, new_file)

        return new_file

    @staticmethod
    def _get_installed_zulu_package_uuid() -> Optional[str]:
        target_folder: Path = config.filesystem.path / 'bin' / 'zulu'
        package_uuid_file = target_folder / '.package_uuid'

        if not package_uuid_file.is_file():
            return None

        version = package_uuid_file.read_text()

        return version

