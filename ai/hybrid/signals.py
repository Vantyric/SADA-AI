"""Signals for review, without interpreting agreement as correctness."""

import re

from ai.integrity import _FIELDS, _question
from ai.language import norm
from ai.quantities import quantities

SENSITIVE = re.compile(r"\b(?:بطاق[ةه]|جواز|هوية|كلمة السر|كلمه السر|تشخيص|جرعة|جرعه|رمز التحقق)\b")


def _comparable(text):
    text = "".join(str(int(c)) if c.isdecimal() else c for c in norm(text))
    return re.findall(r"[+-]?\d+(?:[.,٫٬:/\-]\d+)*|[^\W\d_]+", text)


def materially_different(a, b):
    return _comparable(a) != _comparable(b) or _question(a) != _question(b)


def details(a, b):
    fields = [
        k
        for k in ("negation", "money", "person", "place", "time")
        if _FIELDS[k].findall(norm(a)) != _FIELDS[k].findall(norm(b))
    ]
    if quantities(a) != quantities(b):
        fields.append("number")
    if _question(a) != _question(b):
        fields.append("question")
    if materially_different(a, b):
        fields.append("content")
    return fields


def ambiguous(result):
    return (
        result["status"] != "matched"
        or not result.get("safe", False)
        or bool(result.get("requires_confirmation") or result.get("warnings") or result.get("issues"))
    )
