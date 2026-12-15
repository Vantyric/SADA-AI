"""Private operator CLI. This package never runs a server."""

import argparse
import json
import secrets
from contextlib import closing
from pathlib import Path

from .store import review, split, vault, withdraw
from .temporal import benchmark, preflight
from .vision import capture, preview


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault", type=Path)
    p.add_argument("--backend", choices=["cpu", "holistic"], default="cpu")
    actions = p.add_subparsers(dest="operation", required=True)
    actions.add_parser("id")
    actions.add_parser("smoke")
    actions.add_parser("list")
    actions.add_parser("benchmark")
    actions.add_parser("tcn-benchmark")
    actions.add_parser("preflight")
    record = actions.add_parser("capture")
    record.add_argument("metadata", type=Path)
    record.add_argument("--allow-video", action="store_true")
    approval = actions.add_parser("review")
    approval.add_argument("clip")
    approval.add_argument("role", choices=["deaf", "specialist"])
    approval.add_argument("reviewer")
    remove = actions.add_parser("withdraw")
    remove.add_argument("signer")
    args = p.parse_args()
    if args.operation == "id":
        token = secrets.token_hex(16)
        print(token, split(token))
        return
    if args.operation == "smoke":
        from .vision import smoke

        smoke(args.backend)
        return
    if not args.vault:
        p.error("Pass --vault /absolute/private/folder before the action")
    with closing(vault(args.vault)) as con:
        if args.operation == "list":
            for clip, m, seq, r, s, no in con.execute(
                "SELECT id,meta,frames,reviewer,specialist,rejected FROM clips"
            ):
                meta = json.loads(m)
                print(
                    clip,
                    meta["label"],
                    split(meta["signer"]),
                    json.loads(seq)[-1]["ms"],
                    "ms",
                    "rejected" if no else "approved" if r and s else "pending",
                )
        elif args.operation == "capture":
            meta = json.loads(args.metadata.read_text())
            print("Camera for up to ten seconds. Raw video:", args.allow_video)
            if input("Check signed permissions and frame privacy. Type CAPTURE to begin: ") == "CAPTURE":
                print(
                    capture(con, meta, args.allow_video, confirm=True, backend=args.backend)
                    or "Discarded"
                )
        elif args.operation == "review":
            if preview(con, args.clip):
                decision = input(
                    "Verified rights, consent, local meaning and quality? APPROVE / REJECT / cancel: "
                )
                if decision in ("APPROVE", "REJECT"):
                    review(con, args.clip, args.role, args.reviewer, decision == "APPROVE")
        elif args.operation == "withdraw":
            if input("Permanently remove this signer's clips and reviews? Type DELETE: ") == "DELETE":
                print("Removed:", withdraw(con, args.signer))
        elif args.operation == "preflight":
            print(json.dumps(preflight(con), indent=2, allow_nan=False))
        elif args.operation == "tcn-benchmark":
            from .tcn import from_vault

            print(json.dumps(from_vault(con), indent=2, allow_nan=False))
        elif args.operation == "benchmark":
            print(json.dumps(benchmark(con), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
