"""Fetch only the local runtime files, verified against the upstream pinned revision."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "models"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def matches(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        if len(expected) == 64:
            digest = hashlib.file_digest(f, "sha256")
        else:
            digest = hashlib.sha1(f"blob {path.stat().st_size}\0".encode())
            while chunk := f.read(65536):
                digest.update(chunk)
        return digest.hexdigest() == expected


def fetch(model):
    spec = MANIFEST[model]
    folder = ROOT / model
    folder.mkdir(exist_ok=True)
    for name, expected in spec["files"].items():
        path = folder / name
        if matches(path, expected):
            continue
        print(f"Fetching {model}/{name}", flush=True)
        repo = spec.get("repo", f"Systran/faster-whisper-{model}")
        url = f"https://huggingface.co/{repo}/resolve/{spec['revision']}/{spec.get('prefix', '')}{name}"
        part = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-q",
                "-fsSL",
                "--proto",
                "=https",
                "--retry",
                "3",
                "--max-time",
                "600",
                "-o",
                str(part),
                url,
            ],
            check=True,
        )
        if not matches(part, expected):
            raise ValueError(f"Checksum mismatch: {model}/{name}")
        part.replace(path)


if __name__ == "__main__":
    for model in sys.argv[1:] or ["small"]:
        fetch(model)
