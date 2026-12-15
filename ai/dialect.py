"""SADA-IQ v0.1. A conservative single-turn Iraqi Arabic transducer.

Only a complete rule can produce a paraphrase. Slots copy exact source spans.
No fuzzy generation, confidence values, or unverified sign-language mappings.
"""

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).resolve().parents[1] / "datasets" / "sada-iq"
_RULES = json.loads((_DATA / "lexicon.json").read_text(encoding="utf8"))

# Lists constrain semantic roles, not demographic descriptions. New entities
# require review. An arbitrary Arabic word must never become a name by default.
_TERMS = {
    "name": "محمد أحمد علي زينب مريم حسين سارة نور حيدر مصطفى عبّاس خالد حسن",
    "place": "بغداد البصرة أربيل الموصل كربلاء النجف الناصرية السليمانية كركوك المستشفى الجامعة المدرسة السوق المحطة الصيدلية المطار",
    "side": "اليمنى اليسرى",
    "format": "PDF Word Excel CSV",
    "service": "Zoom Teams WhatsApp Telegram",
}
_NUMBER = r"[0-9٠-٩۰-۹]"
_SLOTS = {
    "time": rf"{_NUMBER}{{1,2}}(?::{_NUMBER}{{2}})?(?: (?:صباحا|مساء|عصرا|بالليل|الظهر))?",
    "date": rf"{_NUMBER}{{1,2}}/{_NUMBER}{{1,2}}/{_NUMBER}{{4}}",
    "number": rf"(?:{_NUMBER}{{1,3}}(?:[,٬]{_NUMBER}{{3}}){{1,3}}|{_NUMBER}{{1,12}})",
}
_NEG = re.compile(r"(?<!\w)(?:ما|مَا|ماني|ماكو|مو|لا|ليس|لست|لم|لن|ما(?:گ|ك|ق)در|ماعندي)(?!\w)")
_QUESTION = re.compile(
    r"(?<!\w)(?:شلون\w*|شوكت|يمتى|وين\w*|ا?شكد|بشكد|شكو\w*|منو|ليش|شنو|هل|اين|متى|كم)(?!\w)"
)
_FOLD = str.maketrans("إأآٱ", "اااا")
_OMIT = re.compile(r"[\u064b-\u065f\u0670ـ]")


def _normalize(text: str) -> tuple[str, list[int]]:
    """Normalize only for matching. Map back to original grapheme boundaries."""
    chars, positions = [], []
    for i, ch in enumerate(text):
        if _OMIT.fullmatch(ch):
            continue
        if ch.isspace():
            if not chars or chars[-1] == " ":
                continue
            ch = " "
        chars.append(ch.translate(_FOLD))
        positions.append(i)
    positions.append(len(text))
    return "".join(chars), positions


@lru_cache(maxsize=1)
def _patterns():
    slots = dict(_SLOTS)
    for key, words in _TERMS.items():
        slots[key] = "|".join(re.escape(_normalize(w)[0]) for w in words.split())
    patterns = []
    for rule, variants, output in _RULES:
        seen = set()
        for variant in variants:
            value = _normalize(variant)[0]
            if value in seen:
                continue
            seen.add(value)
            parts = re.split(r"\{(\w+)\}", value)
            pattern = "".join(
                f"(?P<{part}>{slots[part]})" if i % 2 else re.escape(part)
                for i, part in enumerate(parts)
            )
            if rule == "greeting.health":
                pattern = pattern.replace(r"\ ", r"[،,]? ")
            patterns.append((rule, re.compile(pattern), output))
    return patterns


def _valid(slots: dict[str, str]) -> bool:
    if "time" in slots:
        value, *period = slots["time"].split()
        hour, _, minute = value.partition(":")
        if int(minute or 0) > 59 or int(hour) > 23 or (period and not 1 <= int(hour) <= 12):
            return False
    if "date" in slots:
        day, month, year = map(int, slots["date"].split("/"))
        try:
            date(year, month, day)
        except ValueError:
            return False
    return True


def examples() -> list[dict[str, str]]:
    """Deterministic, concrete lexicon examples only. Never read test cases."""
    examples_list = []
    defaults = {
        "name": "علي",
        "side": "اليمنى",
        "time": "٨:٣٠",
        "date": "٢٤/١٢/٢٠٢٦",
        "place": "بغداد",
        "number": "٥٠٠",
        "format": "PDF",
        "service": "Zoom",
    }
    for _rule, forms, output in _RULES:
        source = forms[0].format(**defaults)
        if output.endswith("؟"):
            source += "؟"
        examples_list.append({"original": source, "simplified": output.format(**defaults)})
    return examples_list


def analyze_legacy(text: str) -> dict[str, Any]:
    """Return original text on uncertainty. 'matched' is not calibrated confidence."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    original = text.strip()
    body = original.rstrip(".!؟?…۔ ").rstrip()
    tail = original[len(body) :]
    question_mark = "؟" in tail or "?" in tail
    key, idx = _normalize(body)
    negated = key not in {"شكو ماكو", "شكو ما كو"} and bool(_NEG.search(key))
    question = question_mark or bool(_QUESTION.search(key))
    result = {
        "original": text,
        "simplified": text,
        "status": "unknown",
        "warnings": [],
        "rule": None,
        "entities": {},
        "negated": negated,
        "question": question,
    }

    def review(message: str):
        result.update(status="review", warnings=[message])
        return result

    if not key or not key.strip():
        return review("أدخل عبارة واضحة لمراجعة معناها.")
    if re.search(r"[\u202a-\u202e\u2066-\u2069]", body) or "\n" in body:
        return review("راجِع ترتيب النص واكتب عبارة واحدة في كل مرة.")

    matches = []
    for rule, pattern, output in _patterns():
        match = pattern.fullmatch(key)
        if match:
            matches.append((rule, match, output))
    if matches:
        candidates = [
            item
            for item in matches
            if (not question_mark or item[2].endswith("؟"))
            and (question_mark or not item[0].endswith(".question"))
        ]
        if len(candidates) != 1:
            return review("قد تكون العبارة سؤالاً أو خبراً. وضّح المقصود قبل المتابعة.")
        rule, match, output = candidates[0]
        if not _valid(match.groupdict()):
            return review("تحقّق من الوقت أو التاريخ المكتوب.")
        values = {k: body[idx[match.start(k)] : idx[match.end(k)]] for k in match.groupdict()}
        rendered = output.format(**values)
        if "!" in tail:
            rendered = rendered.rstrip(".") + "!"
        # Independent guards detect regressions in new templates.
        if (
            negated != bool(_NEG.search(_normalize(rendered)[0]))
            or re.findall(r"\d+", rendered) != re.findall(r"\d+", text)
            or any(value not in rendered for value in values.values())
            or (question and "؟" not in rendered)
        ):
            return review("لم نتمكن من تأكيد حفظ المعنى. راجع النص الأصلي.")
        result.update(
            simplified=rendered,
            status="matched",
            rule=rule,
            entities=values,
            question="؟" in rendered,
        )
        return result

    if negated:
        return review("الجملة تتضمن نفياً أو نهياً. راجع النص الأصلي قبل اعتماده.")
    if re.search(r"\d", key):
        return review("تحتوي العبارة أرقاماً لم نتحقق من سياقها. تأكّد منها.")
    if question or re.search(r"(?<!\w)(?:عيني|حساب|دير|بالك|باچر|باجر|يمّي|يمي|زين|اكو)(?!\w)", key):
        return review("المعنى يعتمد على السياق. أضف تفاصيل أو صحّح العبارة.")
    result["warnings"] = ["هذه العبارة خارج القاموس الحالي. احتفظنا بالنص كما هو."]
    return result


def analyze(text: str, context: str = "") -> dict[str, Any]:
    """v0.2 guarded analysis. Context is one previous turn, never stored."""
    from ai.language import guarded

    return guarded(text, context)
