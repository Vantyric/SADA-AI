"""Build and verify a source ZIP from a clean, committed Git tree."""

import hashlib
import subprocess
from pathlib import Path
from zipfile import ZipFile


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Commit project changes before building the source bundle.")
    commit = git("rev-parse", "HEAD").decode().strip()
    destination = Path("private") / f"SADA-AI-{commit[:12]}.zip"
    destination.parent.mkdir(exist_ok=True)
    tmp = destination.with_suffix(".tmp")
    with tmp.open("wb") as out:
        subprocess.run(["git", "archive", "--format=zip", "HEAD"], stdout=out, check=True)
    with ZipFile(tmp) as archive:
        expected = set(git("ls-files", "-z").decode().split("\0")) - {""}
        assert archive.testzip() is None
        assert expected == {name for name in archive.namelist() if not name.endswith("/")}
        assert archive.comment.decode() == commit
    tmp.replace(destination)
    with destination.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    print(f"{digest}  {destination}")


if __name__ == "__main__":
    main()
