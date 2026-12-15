"""Conservative proposal gate. This is a finite-domain consistency test, not entailment."""

import re
from difflib import SequenceMatcher

from ai.language import AMOUNT, CURRENCY, DAY, NAME, PLACE, POLARITY, TIME, candidate, norm
from ai.quantities import quantities

MESSAGES = {
    "negation": "تغيّر النفي أو الإثبات. راجع المقصود.",
    "number": "تغيّر رقم أو مقدار. تأكد من القيمة.",
    "money": "تحقّق من المبلغ ونوع العملة.",
    "person": "تغيّر اسم شخص أو حُذف أو أُضيف.",
    "place": "تغيّر المكان أو مسار الرحلة.",
    "time": "راجع اليوم والتاريخ والساعة.",
    "intent": "تغيّر الفعل أو المقصود.",
    "content": "قد تكون هناك معلومات مضافة أو محذوفة. راجع النص.",
    "unknown": "المعنى غير مدعوم بوضوح. اكتب العبارة بطريقة أخرى.",
    "ambiguity": "تحتمل العبارة أكثر من معنى. وضّح المقصود.",
    "question": "راجع ما إذا كانت العبارة سؤالاً أم خبراً.",
}


def bounded(pattern):
    return re.compile(r"(?<!\w)(?:" + pattern + r")(?!\w)")


_FIELDS = {
    "negation": POLARITY,
    "number": bounded(AMOUNT + r"|\d+"),
    "money": bounded(AMOUNT + " " + CURRENCY + "|" + CURRENCY),
    "person": bounded(NAME),
    "place": bounded(PLACE),
    "time": bounded(
        DAY + "|الساعة " + TIME + r"|\d{1,2}/\d{1,2}/\d{4}|\d{1,2}:\d{2}|غدا|الان|مساء|صباحا"
    ),
    "intent": bounded(
        r"احضر|الحضور|يسافر|ساذهب|ساحضر|استطيع|اذهب|الذهاب|تذهب|اذهبي|اذهبوا|تات|تاتي|ياتي|تعال|تحدث|ارسل|ادفع|دفعت|لدي|موعدي|اريد|انتبه|اشتر|اشعر|يوجد|اكتب|استخدم|اتصل|افتح|اشتري|اعطي|خذ|تذهب|اترك|اذن|الغي|الغاء|تاجيل"
    ),
}


def normalized(text):
    # Accept changes of decimal glyph, spacing, vocalisation and terminal punctuation.
    return "".join(str(int(ch)) if ch.isdecimal() else ch for ch in norm(text)).rstrip(" .!؟?۔")


def _question(text):
    return any(c in text for c in ("؟", "?")) or bool(
        re.match(r"(هل|اين|كم|كيف|متى|من|ما اسم)\b", norm(text))
    )


def _differences(expected, proposed):
    a, b = expected.split(), proposed.split()
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    return [" ".join(a[i:j] or b[k:end]) for op, i, j, k, end in matcher.get_opcodes() if op != "equal"][
        :4
    ]


def verify(source: str, proposed: str, context: str = "") -> dict:
    """Check a proposal against a licensed frame, never against free retrieval itself.

    Unknown frames are held for human review even when a candidate looks similar.
    Returns no probability and never retains the provided text.
    """
    frame = candidate(source, context, retrieval=False)
    supported = frame["status"] == "matched"
    expected = frame["simplified"] if supported else source
    known, new = normalized(expected), normalized(proposed)
    flags = []
    fragments = []
    raw = norm(source)
    negs = POLARITY.findall(raw)
    if not supported:
        ambiguous = (
            frame["status"] == "review"
            or len(negs) > 1
            or raw.strip(".؟?") in {"شكد", "عيني", "حساب", "زين", "اكو", "يمه"}
        )
        flags.append("ambiguity" if ambiguous else "unknown")
        fragments = [source.strip()[:100]] if source.strip() else []
    # Candidate lookup and polarity comparison are independent. The fixed
    # idiom شكو ماكو is a question about news despite its apparent polarity.
    if supported and frame["rule"] not in {"sequence", "greeting.news", "social.ask"}:
        if len(negs) != len(POLARITY.findall(new)):
            flags.append("negation")
    if known != new:
        for label, pattern in _FIELDS.items():
            if label == "number":
                changed = quantities(known) != quantities(new)
            else:
                changed = pattern.findall(known) != pattern.findall(new)
            if changed and label not in flags:
                flags.append(label)
        flags.append("content")
        if supported:
            fragments = _differences(expected, proposed)
    if _question(expected) != _question(proposed):
        flags.append("question")
        if not fragments:
            fragments = [source.strip()[:100]]
    if not proposed.strip() or not known:
        if "unknown" not in flags:
            flags.append("unknown")
    high = any(f not in {"ambiguity", "unknown"} for f in flags)
    return dict(
        safe=not flags,
        flags=flags,
        issues=[MESSAGES[f] for f in flags],
        risk="high" if high else "review" if flags else "low",
        fragments=fragments,
    )
