import click
import requests
from pathlib import Path
from ..config import config
from tqdm import tqdm

@click.group()
def tools():
    pass


@tools.command(name="update")
@click.option('--name',
              type=click.Choice(["JAVA", "PSRV"], case_sensitive=False),
              multiple=True,
              )
def update(name):
    _update_psrv()
    _update_java()


def _update_psrv():
    _download_file("https://psrv.pages.hsoftware.com/fmk2-psrv/jars/psrv-dev-latest.jar", "psrv.jar")

def _update_java():
    _download_file("https://cdn.azul.com/zulu/bin/zulu17.54.21-ca-jdk17.0.13-win_x64.zip", "zulu.zip")


def _download_file(url: str, filename: str, chunk_size=1024):
    bin_path = Path(config.filesystem.path) / "bin"

    Path(bin_path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )

    with requests.get(url, stream=True) as response:
        total = int(response.headers.get("content-length", 0))
        filepath = bin_path / filename

        with open(filepath, "wb") as file, tqdm(desc=filename, total=total, unit="iB", unit_scale=True, unit_divisor=1024) as bar:
            for chunk in response.iter_content(chunk_size=10 * 1024):
                size = file.write(chunk)
                bar.update(size)
