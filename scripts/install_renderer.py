"""Install the pinned Linux x86-64 CPU renderer and model in the private data directory."""

import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

DATA = Path(__file__).resolve().parents[1] / "data"
RELEASE = "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1221-9e2415c"
MODEL = "https://huggingface.co/samoudi/sd-turbo-gguf/resolve/main/sd_turbo_q4_0.gguf"


def download(url: str, destination: Path, checksum: str) -> None:
    if destination.exists() and digest(destination) == checksum:
        return
    print(f"Downloading {destination.name}", flush=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as f:
        partial = Path(f.name)
    try:
        with urlopen(url, timeout=120) as response, partial.open("wb") as output:
            shutil.copyfileobj(response, output)
        if digest(partial) != checksum:
            raise ValueError(f"Checksum mismatch for {destination.name}")
        partial.chmod(0o644)
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


if __name__ == "__main__":
    models = DATA / "models"
    models.mkdir(parents=True, exist_ok=True)
    download(
        MODEL,
        models / "sd_turbo_q4_0.gguf",
        "d069ef2b2d3d5c2465662d706c242a1016db56163c109bd7e3008a94cdd00359",
    )
    renderer = DATA / "sd-9e2415c"
    if not renderer.is_dir():
        with tempfile.TemporaryDirectory(dir=DATA) as work:
            archive = Path(work) / "renderer.zip"
            download(
                f"{RELEASE}/sd-master-9e2415c-bin-Linux-Ubuntu-24.04-x86_64.zip",
                archive,
                "2d7ea84296735ef79c3ed64a704ebe98188426191e253f167987446d4b3ab7be",
            )
            with ZipFile(archive) as binary:
                binary.extractall(Path(work) / "bin")
            executable = Path(work) / "bin" / "sd-cli"
            executable.chmod(0o755)
            os.rename(executable.parent, renderer)
    print("Local renderer ready.")
