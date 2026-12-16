"""Operator CLI for offline review. The browser cannot mutate the library."""

import argparse
import json
import sys
from pathlib import Path

from .library import Library, configured_vault
from .schema import Entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=configured_vault())
    commands = parser.add_subparsers(dest="op", required=True)
    add = commands.add_parser("add")
    add.add_argument("metadata", type=Path)
    add.add_argument("video", type=Path)
    commands.add_parser("list")
    path = commands.add_parser("review")
    path.add_argument("clip")
    path.add_argument("role", choices=["deaf", "specialist"])
    path.add_argument("reviewer")
    retire = commands.add_parser("retire")
    retire.add_argument("clip")
    motion = commands.add_parser("motion-check")
    motion.add_argument("motion", type=Path)
    args = parser.parse_args()
    library = Library(args.vault)
    try:
        if args.op == "add":
            entry = Entry.model_validate_json(args.metadata.read_bytes())
            print(library.add(args.video, entry))
        elif args.op == "list":
            print(json.dumps(library.list_pending(), ensure_ascii=False))
        elif args.op == "review":
            with library.connect() as db:
                row = (
                    db.execute("SELECT * FROM clips WHERE id=? AND retired=0", (args.clip,)).fetchone()
                    if db
                    else None
                )
            if row is None or not library.file(row, verify_bytes=True):
                raise ValueError("Clip missing or changed")
            entry = Entry.model_validate_json(row["metadata"])
            print(library.file(row))
            print("Meaning:", entry.meaning, "Variant:", entry.label, "Category:", entry.category)
            for a in entry.aliases:
                print("Approved alias candidate:", a.text, a.context or "any context")
            decision = input(
                "Review the entire clip and confirm the consent and rights on file. APPROVE / REJECT / cancel: "
            )
            if decision in {"APPROVE", "REJECT"}:
                library.review(args.clip, args.role, args.reviewer, decision == "APPROVE")
        elif args.op == "retire":
            if input("Revoke playback and delete stored video? Type RETIRE: ") == "RETIRE":
                library.retire(args.clip)
        elif args.op == "motion-check":
            from .motion import read_motion

            clip = read_motion(args.motion)
            print(f"{len(clip.frames)} keyframes, {clip.frames[-1].t:.2f}s; technical validation only.")
    except (OSError, ValueError) as exc:
        # Do not echo malformed records, local file content, or permission references.
        print(
            f"Operation held ({type(exc).__name__}). Check input and private permissions.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
