"""Fail if a key pattern or configured credential occurs in tracked Git content."""

import re
import subprocess
from pathlib import Path

from ai.hybrid.config import ROOT, load_settings

PATTERNS = (
    re.compile(rb"(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{24,}"),
    re.compile(rb"(?<![A-Za-z0-9])AIza[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])"),
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def dotenv_tracked(path):
    return path.name.startswith(".env") and path.name != ".env.example"


def main():
    settings = load_settings()
    if settings.issue:
        raise SystemExit("Check local .env permissions/model settings before scanning.")
    exact = [v.encode() for v in settings.keys.values() if v]

    def hit(data):
        return any(k in data for k in exact) or any(reg.search(data) for reg in PATTERNS)

    found = 0
    for path in git("ls-files", "-z").decode().split("\0"):
        if path:
            file = ROOT / path
            if dotenv_tracked(file) or (
                file.is_file() and not file.is_symlink() and hit(file.read_bytes())
            ):
                found += 1
    paths = git("rev-list", "--objects", "--all", "--reflog").decode().splitlines()
    if any(" " in line and dotenv_tracked(Path(line.split(" ", 1)[1])) for line in paths):
        found += 1
    objects = b"".join(line.split()[0].encode() + b"\n" for line in paths)
    batch = subprocess.check_output(["git", "cat-file", "--batch"], input=objects, cwd=ROOT)
    offset = blobs = 0
    while offset < len(batch):
        end = batch.index(b"\n", offset)
        _sha, kind, size = batch[offset:end].split()
        size = int(size)
        if kind == b"blob":
            blobs += 1
            if hit(memoryview(batch)[end + 1 : end + 1 + size].tobytes()):
                found += 1
        offset = end + size + 2
    if found:
        raise SystemExit(f"Secret check blocked: {found} potential matches. No values printed.")
    print(f"Secret check: no matches in tracked files or {blobs} historical Git blobs.")


if __name__ == "__main__":
    main()
