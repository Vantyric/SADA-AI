"""Validate a local SADA-IQ inventory before any model sees its samples.

No recording, uploads or file content logging. This tests declared metadata;
a human custodian must verify authorization, identities and source files.
"""

import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

_ID = re.compile(r"[a-f0-9]{32}")
_SHA = re.compile(r"[a-f0-9]{64}")
_SPLITS = {
    "train": "local_train",
    "validation": "local_evaluate",
    "test": "local_evaluate",
}
_FIELDS = {
    "participant_id",
    "session_id",
    "sample_id",
    "source_id",
    "consent_id",
    "sha256",
    "consent",
    "expires",
    "split",
    "modality",
    "permission",
    "review",
    "reviewer_id",
    "region",
}


class InvalidManifest(ValueError):
    """Messages intentionally never include user input."""


def _parse(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise InvalidManifest("duplicate field")
    return out


def validate(rows, *, today=None):
    """Require an inventory covering *all* study splits, including derivatives."""
    today = today or date.today()
    ids, hashes, groups = set(), set(), {}
    counts = Counter()
    for line, row in enumerate(rows, 1):

        def require(condition, reason, line=line):
            if not condition:
                raise InvalidManifest(f"row {line}: {reason}")

        require(type(row) is dict and set(row) == _FIELDS, "missing or unexpected fields")
        require(all(isinstance(v, str) for v in row.values()), "expected strings")
        for key in (
            "participant_id",
            "sample_id",
            "session_id",
            "source_id",
            "consent_id",
        ):
            require(_ID.fullmatch(row[key]), "expected random 128-bit ID")
        require(_SHA.fullmatch(row["sha256"]), "invalid digest format")
        require(
            row["sample_id"] not in ids and row["sha256"] not in hashes,
            "duplicate sample",
        )
        ids.add(row["sample_id"])
        hashes.add(row["sha256"])
        split = row["split"]
        require(split in _SPLITS, "unknown split")
        require(
            row["region"] in {"north", "central", "south", "west", "unspecified"},
            "invalid region",
        )
        require(row["modality"] in {"speech", "sign", "unknown_sign"}, "unknown modality")
        require(
            row["consent"] == "granted" and row["permission"] == _SPLITS[split],
            "missing authorization",
        )
        try:
            expiry = date.fromisoformat(row["expires"])
        except ValueError:
            raise InvalidManifest(f"row {line}: invalid expiry") from None
        require(expiry >= today, "expired authorization")
        require(
            _ID.fullmatch(row["reviewer_id"]) and row["reviewer_id"] != row["participant_id"],
            "reviewer required",
        )
        if row["modality"] == "speech":
            require(row["review"] == "transcript_checked", "check transcript")
        else:
            require(
                row["review"] in {"iraqi_deaf_reviewer", "iraqi_sign_specialist"},
                "sign review required",
            )
        for key in ("participant_id", "session_id", "source_id", "consent_id"):
            require(groups.setdefault((key, row[key]), split) == split, "cross-split group")
        counts[split] += 1
    if set(counts) != set(_SPLITS):
        raise InvalidManifest("supply train, validation and test together")
    return dict(counts)


def _read(f):
    for line, raw in enumerate(f, 1):
        try:
            yield json.loads(raw, object_pairs_hook=_parse)
        except (ValueError, RecursionError):
            raise InvalidManifest(f"row {line}: invalid JSON record") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    try:
        with args.inventory.open(encoding="utf8") as f:
            print(json.dumps(validate(_read(f)), sort_keys=True))
    except InvalidManifest as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, UnicodeError):
        parser.exit(1, "Cannot read local UTF-8 inventory.\n")


if __name__ == "__main__":
    main()
