"""Private local video vault. Review binds the exact metadata and bytes."""

import hashlib
import os
import re
import secrets
import sqlite3
import stat
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import av

from .schema import Entry

MAX_MEDIA = 24 * 1024 * 1024
VIDEO_TYPES = {"mp4": "video/mp4", "webm": "video/webm"}
ROLES = {"deaf", "specialist"}
ROOT = Path(__file__).resolve().parents[1]
SCHEMA = """
CREATE TABLE IF NOT EXISTS clips(
    id TEXT PRIMARY KEY, metadata TEXT NOT NULL, extension TEXT NOT NULL, sha TEXT NOT NULL,
    retired INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reviews(
    clip TEXT NOT NULL REFERENCES clips(id), role TEXT NOT NULL, reviewer TEXT NOT NULL,
    approved INTEGER NOT NULL, revision TEXT NOT NULL,
    PRIMARY KEY(clip, role), UNIQUE(clip, reviewer)
);
"""


def configured_vault():
    return Path(os.getenv("SADA_VISUAL_VAULT", str(ROOT / "private" / "visual-sign"))).expanduser()


def private(path, *, directory=False):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return False
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(st.st_mode) or st.st_mode & 0o077 or st.st_uid != os.getuid():
        raise ValueError("Vault files and directories must be private, owned, and regular")
    return True


def hash_file(source):
    with source.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def inspect_video(source):
    if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= MAX_MEDIA:
        raise ValueError("Choose a local video up to 24 MiB")
    ext = source.suffix.lower().lstrip(".")
    if ext not in VIDEO_TYPES:
        raise ValueError("Choose an H.264 MP4 or VP8/VP9 WebM video")
    try:
        with source.open("rb") as probe:
            header = probe.read(4096)
        if (ext == "mp4" and header[4:8] != b"ftyp") or (
            ext == "webm" and (not header.startswith(bytes.fromhex("1a45dfa3")) or b"webm" not in header)
        ):
            raise ValueError("Cannot decode this video container")
        detected = "mov" if ext == "mp4" else "matroska"
        with (
            source.open("rb") as video_file,
            av.open(
                video_file,
                format=detected,
                options={"enable_drefs": "0", "protocol_whitelist": "file,pipe"},
            ) as media,
        ):
            video = media.streams.video
            duration = (media.duration or 0) / av.time_base
            allowed = {"mp4": {"h264"}, "webm": {"vp8", "vp9"}}
            if (
                len(media.streams) != 1
                or len(video) != 1
                or not 0.25 <= duration <= 45
                or video[0].codec_context.name not in allowed[ext]
                or not 64 <= video[0].cctx.width <= 1920
                or not 64 <= video[0].cctx.height <= 1920
                or not next(media.decode(video=0), None)
            ):
                raise ValueError(
                    "A playable silent video, 0.25–45 seconds, with one video stream is required"
                )
    except (av.FFmpegError, EOFError):
        raise ValueError("Cannot decode this video") from None
    return ext


class Library:
    def __init__(self, location):
        self.path = Path(location).absolute()
        self.media = self.path / "media"
        self.db = self.path / "vault.sqlite"

    @contextmanager
    def connect(self, *, write=False):
        if write:
            self.path.mkdir(parents=True, mode=0o700, exist_ok=True)
        if not private(self.path, directory=True):
            yield None
            return
        if write:
            self.media.mkdir(mode=0o700, exist_ok=True)
        private(self.media, directory=True)
        if write and not self.db.exists() and not self.db.is_symlink():
            try:
                os.close(os.open(self.db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            except FileExistsError:
                pass
        if not private(self.db):
            yield None
            return
        db = sqlite3.connect(self.db.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("PRAGMA foreign_keys=ON")
                if write:
                    db.executescript(SCHEMA)
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def add(self, source, entry):
        # Copy then decode the exact saved bytes. No FFmpeg URL or playlist is accepted.
        if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= MAX_MEDIA:
            raise ValueError("Choose a local video up to 24 MiB")
        ext = source.suffix.lower().lstrip(".")
        if ext not in VIDEO_TYPES:
            raise ValueError("Choose an H.264 MP4 or VP8/VP9 WebM video")
        clip = secrets.token_hex(16)
        dest = self.media / f"{clip}.{ext}"
        created = False
        try:
            with self.connect(write=True) as db, source.open("rb") as original:
                fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                created = True
                with os.fdopen(fd, "wb") as target:
                    remaining = MAX_MEDIA
                    while block := original.read(128 * 1024):
                        remaining -= len(block)
                        if remaining < 0:
                            raise ValueError("Video exceeds the size limit")
                        target.write(block)
                inspect_video(dest)
                db.execute(
                    "INSERT INTO clips (id, metadata, extension, sha) VALUES (?, ?, ?, ?)",
                    (clip, entry.model_dump_json(), ext, hash_file(dest)),
                )
        except BaseException:
            if created:
                dest.unlink(missing_ok=True)
            raise
        return clip

    def file(self, row, *, verify_bytes=False):
        if not re.fullmatch("[a-f0-9]{32}", row["id"]) or row["extension"] not in VIDEO_TYPES:
            return None
        path = self.media / f"{row['id']}.{row['extension']}"
        if private(path) and 0 < path.stat().st_size <= MAX_MEDIA:
            if not verify_bytes or hash_file(path) == row["sha"]:
                return path
        return None

    @staticmethod
    def revision(row):
        return hashlib.sha256((row["sha"] + row["extension"] + row["metadata"]).encode()).hexdigest()

    def review(self, clip, role, reviewer, approved):
        if role not in ROLES or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,63}", reviewer):
            raise ValueError("Use a supported role and a private reviewer reference")
        with self.connect(write=True) as db:
            row = db.execute("SELECT * FROM clips WHERE id = ? AND retired = 0", (clip,)).fetchone()
            if row is None or (approved and not self.file(row, verify_bytes=True)):
                raise ValueError("Clip unavailable or changed")
            entry = Entry.model_validate_json(row["metadata"])
            if reviewer == entry.rights.signer_ref:
                raise ValueError("Reviewer must be independent of signer")
            existing = db.execute(
                "SELECT role FROM reviews WHERE clip=? AND reviewer=?", (clip, reviewer)
            ).fetchone()
            if existing and existing["role"] != role:
                raise ValueError("Deaf reviewer and specialist must be distinct")
            db.execute(
                "INSERT INTO reviews VALUES(?,?,?,?,?) ON CONFLICT(clip,role) DO UPDATE SET "
                "reviewer=excluded.reviewer, approved=excluded.approved, revision=excluded.revision",
                (clip, role, reviewer, int(approved), self.revision(row)),
            )

    def retire(self, clip):
        with self.connect(write=True) as db:
            row = db.execute("SELECT * FROM clips WHERE id=?", (clip,)).fetchone()
            if row is None:
                raise ValueError("Unknown clip")
            db.execute("UPDATE clips SET retired=1 WHERE id=?", (clip,))
        if path := self.file(row):
            path.unlink()

    def _active(self, db, clip=None):
        if db is None:
            return
        rows = db.execute(
            "SELECT * FROM clips WHERE retired=0" + (" AND id=?" if clip else ""),
            (clip,) if clip else (),
        )
        for row in rows:
            entry = Entry.model_validate_json(row["metadata"])
            if entry.rights.expires and entry.rights.expires < date.today():
                continue
            review = db.execute(
                "SELECT role, reviewer FROM reviews WHERE clip=? AND approved=1 AND revision=?",
                (row["id"], self.revision(row)),
            ).fetchall()
            if {r["role"] for r in review} == ROLES and self.file(row):
                yield row, entry

    def active(self):
        with self.connect() as db:
            return list(self._active(db))

    def get(self, clip, *, download=False):
        with self.connect() as db:
            for row, entry in self._active(db, clip):
                if download and not entry.rights.download:
                    return None
                if path := self.file(row, verify_bytes=True):
                    return path, VIDEO_TYPES[row["extension"]]
        return None

    def list_pending(self):
        with self.connect() as db:
            if db is None:
                return []
            active = {r["id"] for r, _ in self._active(db)}
            return [
                {
                    "id": r["id"],
                    "phrase_id": Entry.model_validate_json(r["metadata"]).phrase_id,
                    "state": "retired" if r["retired"] else "active" if r["id"] in active else "held",
                }
                for r in db.execute("SELECT * FROM clips ORDER BY rowid")
            ]
