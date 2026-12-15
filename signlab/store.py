"""Private research vault. No communication with the web service."""

import json
import os
import re
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

FIELDS = {
    "signer",
    "label",
    "meaning",
    "variant",
    "light",
    "angle",
    "consent_ref",
    "rights_ref",
    "raw",
    "permission",
    "consent",
}
ID = r"[a-f0-9]{32}"


def identifier(s):
    if not isinstance(s, str) or not re.fullmatch(ID, s):
        raise ValueError("Use a random 32-character lower-case hex ID.")
    return s


def validate(meta):
    if set(meta) != FIELDS or meta["consent"] is not True or type(meta["raw"]) is not bool:
        raise ValueError("Missing explicit permission or incorrect metadata.")
    for key in ("signer", "consent_ref", "rights_ref"):
        identifier(meta[key])
    for key, choices in {
        "light": ("low", "daylight", "artificial", "mixed"),
        "angle": ("front", "left", "right", "above"),
        "permission": ("evaluation", "research"),
    }.items():
        if meta[key] not in choices:
            raise ValueError(key)
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,39}", meta["label"]):
        raise ValueError("Invalid label")
    for key in ("meaning", "variant"):
        value = meta[key]
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 120
            or not all(c.isalpha() or c in " -؟،" for c in value)
        ):
            raise ValueError(key)
    if meta["label"] == "UNKNOWN" and split(meta["signer"]) == "train":
        raise ValueError("Reserve unknowns for evaluation")
    if meta["permission"] == "evaluation" and split(meta["signer"]) != "test":
        raise ValueError("Evaluation-only permission requires a test signer.")


def split(signer):
    n = int(identifier(signer), 16) % 10
    return "train" if n < 6 else "dev" if n < 8 else "test"


def vault(folder):
    root = Path(folder).expanduser()
    repo = Path(__file__).resolve().parents[1]
    if not root.is_absolute() or root.is_symlink() or root.resolve().is_relative_to(repo):
        raise ValueError("Choose a dedicated absolute folder outside this checkout.")
    if any((parent / ".git").exists() for parent in [root.resolve(), *root.resolve().parents]):
        raise ValueError("Do not store recordings inside Git.")
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise PermissionError("Private directory required (mode 700).")
    db = root / "signlab.sqlite"
    if db.is_symlink() or (db.exists() and (db.stat().st_nlink != 1 or db.stat().st_mode & 0o077)):
        raise PermissionError("Unsafe vault file")
    if not db.exists():
        db.touch(mode=0o600, exist_ok=False)
    con = sqlite3.connect(db)
    con.execute("PRAGMA secure_delete=ON")
    con.execute("PRAGMA temp_store=MEMORY")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS clips(
        id TEXT PRIMARY KEY, signer TEXT, meta TEXT, captured TEXT, frames TEXT,
        reviewer TEXT, specialist TEXT, rejected INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS preview(clip TEXT,idx INTEGER,data BLOB,PRIMARY KEY(clip,idx));
    """)
    return con


def save(con, meta, frames, raw=()):
    validate(meta)
    if len(raw) != (len(frames) if meta["raw"] else 0):
        raise ValueError("Raw recording conflicts with permission")
    if not 4 <= len(frames) <= 120:
        raise ValueError("Capture 4 to 120 frames")
    last = -1
    for f in frames:
        if set(f) != {"ms", "left", "right", "body", "face"} or not last < f["ms"] <= 15000:
            raise ValueError("Invalid timing")
        for k, n in [("left", 21), ("right", 21), ("face", 468), ("body", 33)]:
            pts = f[k]
            if pts is not None and (np.shape(pts) != (n, 3) or not np.isfinite(pts).all()):
                raise ValueError("Invalid landmarks")
        last = f["ms"]
    if not any(f["left"] or f["right"] for f in frames):
        raise ValueError("No hand detected")
    clip = secrets.token_hex(16)
    with con:
        con.execute(
            "INSERT INTO clips(id,signer,meta,captured,frames) VALUES(?,?,?,?,?)",
            (
                clip,
                meta["signer"],
                json.dumps(meta),
                datetime.now(UTC).isoformat(),
                json.dumps(frames, allow_nan=False),
            ),
        )
        con.executemany("INSERT INTO preview VALUES(?,?,?)", ((clip, i, b) for i, b in enumerate(raw)))
    return clip


def review(con, clip, role, reviewer, approved):
    attr = {"deaf": "reviewer", "specialist": "specialist"}[role]
    identifier(reviewer)
    with con:
        row = con.execute(
            "SELECT signer,reviewer,specialist,rejected FROM clips WHERE id=?", (identifier(clip),)
        ).fetchone()
        if not row or row[-1] or reviewer in row[:3] or row[1 if role == "deaf" else 2]:
            raise ValueError("Invalid or duplicate review")
        if type(approved) is not bool:
            raise ValueError("Explicit decision required")
        con.execute(
            f"UPDATE clips SET {attr}=?, rejected=? WHERE id=?", (reviewer, int(not approved), clip)
        )


def withdraw(con, signer):
    identifier(signer)
    with con:
        con.execute("DELETE FROM preview WHERE clip IN (SELECT id FROM clips WHERE signer=?)", (signer,))
        return con.execute("DELETE FROM clips WHERE signer=?", (signer,)).rowcount


def approved_rows(con):
    for signer, meta, frames in con.execute(
        "SELECT signer,meta,frames FROM clips WHERE reviewer IS NOT NULL AND specialist IS NOT NULL AND rejected=0"
    ):
        m = json.loads(meta)
        validate(m)
        if signer != m["signer"]:
            raise ValueError("Signer mismatch")
        yield split(signer), m, json.loads(frames)
