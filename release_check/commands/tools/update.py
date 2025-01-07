import os
import zipfile
import shutil
import click
import requests
from pathlib import Path

from click import ClickException

from ...core.config import config
from tqdm import tqdm
import platform


@click.command(name="update")
@click.argument('names',
                type=click.Choice(["java", "psrv"]),
                nargs=-1,
                )
def update(names: tuple[str, ...]):
    """Update the PSRV, its CLI, and Java JDK"""
    if "psrv" in names or not names:
        _update_psrv()
        _update_psrv_cli()
    if "java" in names or not names:
        _update_java()


def _update_psrv():
    temp_file = _download_file(
        "https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-dev-latest.jar",
        "psrv.jar",
        to_cache=True
    )
    path: Path = config.filesystem.path / 'bin' / 'psrv'
    path.mkdir(parents=True, exist_ok=True)
    new_file = path / temp_file.name
    shutil.move(temp_file, new_file)

    click.echo(f"PSRV installed to: {new_file.resolve()}\n")
    return new_file


def _update_psrv_cli():
    temp_file = _download_file(
        "https://artifactory.hsoftware.com/artifactory/ingalys-release/com.ingalys.psrv/psrv-cli/6.65.0/psrv-cli-6.65.0-all.jar",
        "psrv-cli.jar",
        to_cache=True
    )
    path: Path = config.filesystem.path / 'bin' / 'psrv'
    path.mkdir(parents=True, exist_ok=True)
    new_file = path / temp_file.name
    shutil.move(temp_file, new_file)

    click.echo(f"PSRV CLI installed to: {new_file.resolve()}\n")
    return new_file


def _get_appropriate_jdk():
    azul_metadata_api_base_url = "https://api.azul.com/metadata/v1"
    endpoint = "/zulu/packages"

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
        "java_package_type": "jdk",  # 'jdk', 'jre'
        "javafx_bundled": "false",
        "crac_supported": "false",
        #"crs_supported":"false",
        "latest": "true",
        "distro_version": "17",
        "release_status": "ga",
        "page": 1,
        "page_size": 100,
    }
    r = requests.get(f"{azul_metadata_api_base_url}/{endpoint}", params=params).json()

    if not r:
        raise ClickException("No matching JDK found for this system")

    highest_build = max(r, key=lambda x: x['openjdk_build_number'])

    return highest_build["download_url"]


def _update_java():
    url = _get_appropriate_jdk()
    file = _download_file(url, "zulu.zip", to_cache=True)
    temp_extract_path: Path = config.cache.path / 'bin' / 'zulu'
    _extract_with_progress(file, temp_extract_path)
    file.unlink(missing_ok=True)

    # Move folder in cache to storage
    extracted_contents = list(temp_extract_path.iterdir())
    if len(extracted_contents) != 1 or not extracted_contents[0].is_dir():
        raise ValueError("Expected a single folder in the zip file")

    jdk_folder = extracted_contents[0]
    target_folder = config.filesystem.path / 'bin' / 'zulu'

    click.echo(f"Moving content to {target_folder}...")
    for item in jdk_folder.iterdir():
        destination = target_folder / item.name

        if destination.exists():
            if destination.is_dir():
                shutil.rmtree(destination)
            else:
                os.remove(destination)

        shutil.move(item, destination)

    shutil.rmtree(temp_extract_path)

    click.echo(f"Java installed to: {target_folder.resolve()}\n")

    return temp_extract_path


def _download_file(url: str, filename: str, chunk_size=1024, to_cache=False):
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

    click.echo(url)
    with requests.get(url, stream=True) as response:
        total = int(response.headers.get("content-length", 0))
        filepath = bin_path / filename

        with open(filepath, "wb") as file, tqdm(desc=filename, total=total, unit="iB", unit_scale=True,
                                                unit_divisor=1024) as bar:
            for chunk in response.iter_content(chunk_size=10 * chunk_size):
                size = file.write(chunk)
                bar.update(size)

    return filepath


def _extract_with_progress(zip_path: Path, extract_path: Path) -> None:
    """Extract a ZIP file while showing a progress bar.

    Args:
        zip_path: Path to the ZIP file
        extract_path: Directory to extract to
    """
    try:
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

    except zipfile.BadZipFile:
        click.echo("Error: The file is not a valid zip file")
    except PermissionError:
        click.echo(f"Error: Permission denied when accessing {extract_path}")
    except Exception as e:
        click.echo(f"Error extracting zip file: {str(e)}")
