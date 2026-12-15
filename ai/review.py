"""A secondary decode may offer an editable candidate. Never replace the transcript."""

import re
from difflib import SequenceMatcher

from ai.dialect import analyze, examples


def glossary():
    return "، ".join(row["original"] for row in examples()[:24])


def eligible(first):
    info = analyze(first)
    return (
        info["status"] != "matched"
        and 3 <= len(first) <= 55
        and not info["negated"]
        and not re.search(r"[\dA-Za-z]", first)
    )


def suggest(first, second):
    if not eligible(first):
        return None
    candidate = analyze(second)
    if (
        candidate["status"] != "matched"
        or candidate["negated"]
        or candidate["entities"]
        or re.search(r"[\dA-Za-z]", second)
    ):
        return None

    def key(s):
        return re.sub(r"[^ء-يچگپ]", "", s)

    a, b = key(first), key(second)
    if not a or not b or SequenceMatcher(None, a, b, autojunk=False).ratio() < 0.62:
        return None
    return second
