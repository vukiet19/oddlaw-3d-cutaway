"""Install the English demo's pinned Kokoro and Faster-Whisper model files."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


MODELS = Path(__file__).resolve().parents[1] / "models"
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
WHISPER_URL = (
    "https://huggingface.co/Systran/faster-whisper-base.en/resolve/"
    "3d3d5dee26484f91867d81cb899cfcf72b96be6c/"
)
KOKORO = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
WHISPER = {
    "config.json": "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb",
    "model.bin": "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef",
    "tokenizer.json": "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
    "vocabulary.txt": "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install(directory, prefix, files):
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in files.items():
        destination = directory / name
        if destination.exists():
            if checksum(destination) != expected:
                raise ValueError(f"Existing file has a different SHA-256. Move it aside first: {destination}")
            print(f"Verified {destination.relative_to(MODELS)}", flush=True)
            continue
        print(f"Downloading {destination.relative_to(MODELS)}", flush=True)
        with NamedTemporaryFile(dir=directory, suffix=".part", delete=False) as stream:
            temp = Path(stream.name)
        try:
            with urlopen(prefix + name, timeout=60) as response, temp.open("wb") as stream:
                shutil.copyfileobj(response, stream, length=1024 * 1024)
            if checksum(temp) != expected:
                raise ValueError(f"Download failed SHA-256 verification: {name}")
            os.rename(temp, destination)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?", choices=("all", "kokoro", "whisper"), default="all")
    args = parser.parse_args()
    if args.model in ("all", "kokoro"):
        install(MODELS, KOKORO_URL, KOKORO)
    if args.model in ("all", "whisper"):
        install(MODELS / "whisper-base.en", WHISPER_URL, WHISPER)


if __name__ == "__main__":
    main()
