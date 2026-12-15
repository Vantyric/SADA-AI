"""Descriptive replay, not an estimate of accepted corrections by human users."""

import json
from pathlib import Path

from ai.dialect import analyze_legacy as analyze
from ai.review import suggest


def replay():
    x, y = (json.loads(Path(f"reports/{m}.json").read_text())["rows"] for m in ("small", "hinted"))
    choices = []
    for a, b in zip(x, y, strict=True):
        if a["sha256"] != b["sha256"]:
            raise ValueError("Use make compare to pair identical inputs")
        candidate = suggest(a["hyp"], b["hyp"])
        if candidate:
            choices.append(
                {
                    "ref": a["ref"],
                    "first": a["hyp"],
                    "proposal": candidate,
                    "condition": a["condition"],
                    "same_rule": analyze(a["ref"])["rule"] == analyze(candidate)["rule"],
                }
            )
    return {"paired": len(x), "proposals": len(choices), "cases": choices}


if __name__ == "__main__":
    print(json.dumps(replay(), ensure_ascii=False, indent=2))
