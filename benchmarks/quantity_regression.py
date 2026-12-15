"""Hand-authored contrast pairs for numeric rendering and value changes."""

import json
import re
from pathlib import Path

from ai.integrity import _FIELDS
from ai.language import norm
from ai.quantities import quantities

SOURCE = Path(__file__).resolve().parents[1] / "datasets/evaluation/quantity-pairs.json"


def v03_numbers(text):
    # Match the v0.3.0 benchmark field algorithm, including digits appended after words.
    text = "".join(str(int(c)) if c.isdecimal() else c for c in norm(text))
    terms = [x for x in _FIELDS["number"].findall(text) if not x.isdecimal()]
    return terms + re.findall(r"[+-]?\d+(?:[.,٫٬:/\-]\d+)*", text)


def run():
    pairs = json.loads(SOURCE.read_text())
    report = {}
    for version, extract in (("0.3.0", v03_numbers), ("0.4.0", quantities)):
        predictions = [extract(a) == extract(b) for a, b, _ in pairs]
        report[version] = {
            "correct": sum(p == r[2] for p, r in zip(predictions, pairs, strict=True)),
            "false_equivalence": sum(p and not r[2] for p, r in zip(predictions, pairs, strict=True)),
            "false_difference": sum(not p and r[2] for p, r in zip(predictions, pairs, strict=True)),
        }
    return {"type": "authored numeric contrast regression cases", "pairs": len(pairs), "results": report}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
