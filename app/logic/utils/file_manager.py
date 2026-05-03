"""File Manager Utilities."""

import shutil
import stat
import zipfile
from collections.abc import Callable
from pathlib import Path

import requests
from tqdm import tqdm

from app.logic.config import config


def download_file(
    url: str,
    filename: str,
    chunk_size: int = 1024,
    *,
    to_cache: bool = False,
    progress_callback: Callable[[float], None] | None = None,
) -> Path:
    """Download a file from a given URL and saves it to a specified location.

    The file can be cached or directly saved to the filesystem based on the `to_cache` flag.
    The method ensures that the target directory exists before saving the file.
    Progress is displayed during the download.

    Args:
        url: The URL of the file to download.
        filename: The name of the file to save the downloaded content as.
        chunk_size: The size of each chunk to download at a time (in bytes). It defaults to 1024 bytes.
        to_cache: A flag indicating whether to save the file in the cache directory or the default filesystem path.
        progress_callback: Optional callback for progress (0.0 to 1.0).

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

    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()

        total = int(response.headers.get("content-length", 0))

        if progress_callback:
            # Use callback for progress
            downloaded = 0
            with Path(filepath).open("wb") as file:
                for chunk in response.iter_content(chunk_size=10 * chunk_size):
                    size = file.write(chunk)
                    downloaded += size
                    if total > 0:
                        progress_callback(downloaded / total)
        else:
            # Use tqdm for progress
            with (
                Path(filepath).open("wb") as file,
                tqdm(
                    desc=filename,
                    total=total,
                    unit="iB",
                    unit_scale=True,
                    unit_divisor=1024,
                ) as bar,
            ):
                for chunk in response.iter_content(chunk_size=10 * chunk_size):
                    size = file.write(chunk)
                    bar.update(size)

    return filepath


def extract_with_progress(  # noqa: C901, PLR0915, PLR0912
    zip_path: Path,
    extract_path: Path,
    progress_callback: Callable[[float], None] | None = None,
) -> None:
    """Extract a ZIP file while showing a progress bar.

    Args:
        zip_path: Path to the ZIP file
        extract_path: Directory to extract to
        progress_callback: Optional callback for progress (0.0 to 1.0).

    Raises:
        ValueError: If a symlink in the archive points outside the extraction directory
    """
    extract_path = extract_path.resolve()
    extract_path.mkdir(parents=True, exist_ok=True)

    def is_symlink(zip_info: zipfile.ZipInfo) -> bool:
        """Check if a ZipInfo object represents a symlink.

        Args:
            zip_info: Information about the zipped file.

        Returns:
            True if symlink, False otherwise.
        """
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

    with zipfile.ZipFile(zip_path, "r") as zip_ref:  # noqa: PLR1702
        # First validate all symlinks
        for file in zip_ref.filelist:
            if is_symlink(file):
                target = zip_ref.read(file).decode()
                symlink_path = extract_path / file.filename
                if not validate_symlink_target(symlink_path, target):
                    msg = f"Symlink {file.filename} with target {target} would point outside extraction directory"
                    raise ValueError(msg)

        # If we get here, all symlinks are safe
        total_size = sum(file.file_size for file in zip_ref.filelist)
        extracted_size = 0

        if progress_callback:
            # Use callback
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
                    Path(link_path).symlink_to(target)
                else:
                    zip_ref.extract(file, extract_path)

                    # Get file permissions from external_attr
                    perms = (file.external_attr >> 16) & 0o777

                    if perms:
                        extracted_path = extract_path / file.filename
                        Path(extracted_path).chmod(perms)

                extracted_size += file.file_size
                if total_size > 0:
                    progress_callback(extracted_size / total_size)

        else:
            # Use tqdm
            with tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                desc=f"Extracting {zip_path.name}",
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
                        Path(link_path).symlink_to(target)
                    else:
                        zip_ref.extract(file, extract_path)

                        # Get file permissions from external_attr
                        perms = (file.external_attr >> 16) & 0o777

                        if perms:
                            extracted_path = extract_path / file.filename
                            Path(extracted_path).chmod(perms)

                    pbar.update(file.file_size)


def move_to_storage(tmp_file: Path, dst_dir: Path) -> Path:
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
