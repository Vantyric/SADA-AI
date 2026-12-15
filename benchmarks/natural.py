"""SADA-IQ Speech. Score consent-cleared, reviewed files outside the checkout.

The custodian must verify consent and freeze the chosen profile before test.
Never print or store participant text, identifiers, paths or predictions.
"""

import argparse
import hashlib
import json
from pathlib import Path

from ai.decoding import transcribe
from ai.speech import MAX_BYTES, Engine, decode
from benchmarks.iq import score
from datasets.validate_manifest import _parse, _read, validate


def evaluate(folder, split, profile, *, load_model):
    folder = folder.resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use a separate protected directory")
    with (folder / "inventory.jsonl").open(encoding="utf8") as stream:
        inventory = list(_read(stream))
    validate(inventory)
    selected = [r for r in inventory if r["modality"] == "speech" and r["split"] == split]
    if not selected or split not in {"validation", "test"}:
        raise ValueError("No evaluation samples")
    refs = json.loads((folder / "references.json").read_text(), object_pairs_hook=_parse)

    def read(row):
        path = folder / (row["sample_id"] + ".wav")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise ValueError("Invalid sample")
        audio = path.read_bytes()
        if hashlib.sha256(audio).hexdigest() != row["sha256"]:
            raise ValueError("Hash mismatch")
        return decode(audio)

    for r in selected:
        ref = refs[r["sample_id"]]
        if not isinstance(ref, str) or not 1 <= len(ref.strip()) <= 400:
            raise ValueError("Invalid transcript")
        read(r)
    model = load_model(profile)
    pairs = [(refs[r["sample_id"]], transcribe(model, read(r), profile)) for r in selected]
    return dict(
        split=split,
        profile=profile,
        clips=len(pairs),
        speakers=len({r["participant_id"] for r in selected}),
        scores={s: score(pairs, s) for s in ("raw", "normalized", "legacy")},
    )


def load_model(profile):
    return Engine("small", "mps" if profile == "balanced" else "cpu").load().model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--profile", choices=["legacy", "balanced"], required=True)
    parser.add_argument("--split", choices=["validation", "test"], default="validation")
    parser.add_argument("--custodian-cleared", action="store_true", required=True)
    parser.add_argument("--frozen", action="store_true")
    args = parser.parse_args()
    if args.split == "test" and not args.frozen:
        parser.error("Freeze the model and scoring plan first")
    try:
        print(json.dumps(evaluate(args.directory, args.split, args.profile, load_model=load_model)))
    except Exception:
        parser.exit(1, "Check study permissions, inventory, audio hashes, transcripts and model.\n")
