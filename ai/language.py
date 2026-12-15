"""SADA Iraqi Language Intelligence. Closed slots plus a sparse local intent index."""

import json
import math
import re
from collections import Counter
from functools import lru_cache

from ai.dialect import _DATA, _SLOTS, _normalize, _valid, analyze_legacy, examples

VOCAB = json.loads((_DATA / "concepts.json").read_text(encoding="utf8"))


def norm(text):
    return _normalize(text.strip())[0].casefold()


def choices(words):
    terms = sorted({norm(w) for w in words}, key=lambda s: (-len(s), s))
    return "(?:" + "|".join(map(re.escape, terms)) + ")"


NAME = r"(?:(?:ام|ابو|ابن) )?" + choices(VOCAB["names"])
PLACE = choices(VOCAB["places"])
ARTICLE = choices([p[1:] for p in VOCAB["places"] if p.startswith("ال")])
DAY = r"(?:اليوم|باچر|باجر|غدا|امس|البارحة|بعد غد|عقب باچر|بعد باچر|(?:يوم )?(?:السبت|الاحد|الاثنين|الثلاثاء|الاربعاء|الخميس|الجمعة))"
HOUR = choices(
    "الواحدة الثانية الثالثة الرابعة الخامسة السادسة السابعة الثامنة التاسعة العاشرة وحدة ثنتين اثنين ثلاثة ثلاث اربعة اربع خمسة خمس ستة ست سبعة سبع ثمانية ثمان تسعة تسع عشرة عشر احدعش اثنعش".replace(
        "_", " "
    ).split()
    + ["الحادية عشرة", "الثانية عشرة"]
)
TIME = rf"(?:{_SLOTS['time']}|{HOUR}(?: (?:ونص|والنصف|وربع|الا ربع))?(?: (?:صباحا|مساء|عصرا|بالليل|الظهر))?)"
ONE = choices(
    "واحد واحدة اثنين اثنان اثنتين ثنين ثلاثة ثلاث اربعة اربع خمسة خمس ستة ست سبعة سبع ثمانية ثمان تسعة تسع".split()
)
TEN = choices("عشرة عشر عشرين ثلاثين اربعين خمسين ستين سبعين ثمانين تسعين".split())
HUNDRED = choices(
    "مئة مائة مية ميتين مئتين مائتين ثلاثمئة ثلاثمائة اربعمئة اربعمائة خمسمئة خمسمائة خمسمية ستمئة سبعمئة ثمانمئة تسعمئة".split()
)
UNTEN = rf"(?:{ONE}(?: و ?{TEN})?|{TEN}|احد عشر|اثنا عشر|{ONE} عشر)"
UNDER = rf"(?:{HUNDRED}(?: و ?{UNTEN})?|{UNTEN})"
LARGE = rf"(?:(?:{UNDER}|{_SLOTS['number']}) (?:الف|الاف|مليون|ملايين)|الف|الفين|الفان|مليون|مليونين)"
AMOUNT = rf"(?:{LARGE}(?: و ?{UNDER})?|{UNDER}|{_SLOTS['number']})"
CURRENCY = r"(?:دينار(?: عراقي)?|دنانير|دولار(?: امريكي)?|دولارات|د\.ع|iqd|usd|يورو)"
DAYS = {"باچر": "غداً", "باجر": "غداً", "عقب باچر": "بعد غد", "بعد باچر": "بعد غد", "البارحة": "أمس"}
SLOTS = {
    "name": NAME,
    "place": PLACE,
    "article": ARTICLE,
    "day": DAY,
    "weekday": r"(?:سبت|احد|اثنين|ثلاثاء|اربعاء|خميس|جمعة)",
    "time": TIME,
    "date": _SLOTS["date"],
    "amount": AMOUNT,
    "currency": CURRENCY,
    "service": r"(?:zoom|teams|whatsapp|telegram|واتساب|زوم)",
    "format": r"(?:pdf|csv|excel|word|pptx|docx)",
}

# Left column is a full-turn grammar. Unmatched tokens prohibit template output.
EXTRA = [
    ("money.have", r"(?:اني )?(?:عندي|وياي|لدي) {amount} {currency}", "لدي {amount} {currency}."),
    ("money.none", r"(?:اني )?(?:ما ?عندي|ما وياي) {amount} {currency}", "ليس لدي {amount} {currency}."),
    ("money.price", r"(?:سعرها|ثمنها) {amount} {currency}", "ثمنها {amount} {currency}."),
    ("money.pay", r"دفعت {amount} {currency}", "دفعت {amount} {currency}."),
    ("money.payment", r"دفعت {amount} {currency} ل{name}", "دفعت {amount} {currency} إلى {name}."),
    ("money.want", r"اريد {amount} {currency}", "أريد {amount} {currency}."),
    ("money.bill", r"(?:الحساب|حسابنا) {amount} {currency}", "المبلغ الإجمالي {amount} {currency}."),
    ("money.ask", r"(?:شكد|اشكد) (?:صار )?(?:السعر|سعره|ثمنه)", "كم السعر؟"),
    ("person.where", r"(?:وين|وينه|وينها) {name}", "أين {name}؟"),
    ("person.locate", r"{name} وين", "أين {name}؟"),
    ("person.call", r"(?:اتصل ب|اتصل على ){name}", "اتصل بـ{name}."),
    ("person.self", r"اسمي {name}", "اسمي {name}."),
    ("person.hello", r"شلون[كچج] (?:يا )?{name}", "كيف حالك يا {name}؟"),
    ("person.arrive", r"(?:شوكت|يمتى) يجي {name}", "متى يأتي {name}؟"),
    ("person.arrive.f", r"(?:شوكت|يمتى) تجي {name}", "متى تأتي {name}؟"),
    ("person.located", r"{name} (?:ب|في ){place}", "{name} في {place}."),
    ("person.visit", r"{name} راح يجي {day}", "{name} سيأتي {day}."),
    ("person.visit.neg", r"{name} ما يجي {day}", "{name} لا يأتي {day}."),
    ("location.self", r"اني (?:ب|في ){place}", "أنا في {place}."),
    ("location.where", r"وين (?:موقع )?{place}", "أين {place}؟"),
    ("location.dest", r"اريد اروح (?:ل|الى )?{place}", "أريد الذهاب إلى {place}."),
    ("location.definite", r"اريد اروح ل{article}", "أريد الذهاب إلى ا{article}."),
    ("location.no", r"ما اريد اروح (?:ل|الى )?{place}", "لا أريد الذهاب إلى {place}."),
    ("location.trip", r"اريد اروح (?:ل|الى )?{place} {day}", "أريد الذهاب إلى {place} {day}."),
    ("location.from", r"اني من {place}", "أنا من {place}."),
    (
        "location.route",
        r"اريد اروح من {place} الى {destination}",
        "أريد الذهاب من {place} إلى {destination}.",
    ),
    (
        "appointment.place",
        r"(?:عندي موعد|موعدي) (?:ب|في ){place} الساعة {time}",
        "لدي موعد في {place} الساعة {time}.",
    ),
    (
        "appointment.date",
        r"(?:عندي موعد|موعدي) (?:يوم |بتاريخ )?{date}(?: الساعة {time})?",
        "لدي موعد بتاريخ {date}{at}.",
    ),
    ("appointment.day", r"(?:عندي موعد|موعدي) {day}(?: الساعة {time})?", "لدي موعد {day}{at}."),
    ("appointment.time", r"(?:عندي موعد|موعدي) الساعة {time}", "لدي موعد الساعة {time}."),
    (
        "appointment.person",
        r"(?:عندي موعد|موعدي) (?:ويا|مع) {name} {day}(?: الساعة {time})?",
        "لدي موعد مع {name} {day}{at}.",
    ),
    ("appointment.not", r"(?:مو {day} موعدي|موعدي مو {otherday})", "موعدي ليس {day}."),
    (
        "visit.no",
        r"(?:اني )?ما ?ا?[گكق]در اجي(?: {day})?(?: الساعة {time})?",
        "لا أستطيع الحضور{when}{at}.",
    ),
    ("visit.yes", r"(?:اني )?ا[گكق]در اجي {day}(?: الساعة {time})?", "أستطيع الحضور {day}{at}."),
    ("visit.day", r"{day} تعال يمي(?: الساعة {time})?", "تعال إليّ {day}{at}."),
    ("visit.no.day", r"{day} ما ?ا?[گكق]در اجي(?: الساعة {time})?", "لا أستطيع الحضور {day}{at}."),
    ("visit.dont", r"لا تجي {day}(?: الساعة {time})?", "لا تأتِ {day}{at}."),
    ("visit.late", r"(?:اني )?راح اتاخر (?:عن )?الموعد(?: {day})?", "سأتأخر عن الموعد{when}."),
    ("visit.miss", r"(?:اني )?ما راح الح[كگق] الموعد(?: {day})?", "لن أتمكن من اللحاق بالموعد{when}."),
    (
        "appointment.change",
        r"(?:تاجل موعدي|اجلوا موعدي) (?:ل|الى ){day}(?: الساعة {time})?",
        "تأجل موعدي إلى {day}{at}.",
    ),
    (
        "appointment.change",
        r"(?:تاجل موعدي|اجلوا موعدي) لل{weekday}(?: الساعة {time})?",
        "تأجل موعدي إلى {day}{at}.",
    ),
    ("send.format", r"دز ?لي ملف {format}", "أرسل لي ملف {format}."),
    ("send.link", r"دز ?لي (?:الرابط|ال ?link|لنك|اللينك)", "أرسل لي الرابط."),
    ("send.person", r"دز ?لي (?:رقم|نمرة) {name}", "أرسل لي رقم {name}."),
    (
        "send.meet",
        r"عندي (?:اجتماع|ميتنغ) {service} {day} الساعة {time}",
        "لدي اجتماع عبر {service} {day} الساعة {time}.",
    ),
]
SLOTS.update(destination=PLACE, otherday=DAY)

SEEDS = json.loads((_DATA / "intent-seeds.json").read_text(encoding="utf8"))
ALIASES = {
    norm(w): norm(concept) for concept, words in VOCAB["concepts"].items() for w in words if " " not in w
}
POLARITY = re.compile(r"(?<!\w)(?:مو|ما|ماكو|لم|لا|لن|ماني|لست|ليس|ما(?:ا?[كگق]در|عندي))(?!\w)")
CONTEXT = [
    ("price", r"سعر|دينار|الحساب|الفاتورة|ثمن", "كم السعر؟"),
    ("time", r"الوقت|الساعة|التوقيت", "كم الساعة؟"),
    ("count", r"العدد|كمية|الكمية", "كم العدد؟"),
]


def signature(text):
    return tuple(ALIASES.get(t, t) for t in norm(text).rstrip(".!?؟").split())


def _features(text):
    features = Counter("concept:" + w for w in signature(text))
    words = norm(text).rstrip(".!?؟")
    for i in range(len(words) - 2):
        features["char:" + words[i : i + 3]] += 0.18
    return features


@lru_cache(maxsize=1)
def _index():
    corpus = [("legacy", e["simplified"], e["original"]) for e in examples()]
    corpus.extend((i, out, form) for i, out, forms in SEEDS for form in forms)
    vectors = [_features(x) for _, _, x in corpus]
    df = Counter(w for row in vectors for w in row)
    idf = {word: 1 + math.log((1 + len(corpus)) / (1 + n)) for word, n in df.items()}
    return idf, [
        (tag, out, form, _unit(row, idf)) for (tag, out, form), row in zip(corpus, vectors, strict=True)
    ]


def _unit(row, idf):
    result = {w: n * idf.get(w, 5) for w, n in row.items()}
    magnitude = math.sqrt(sum(v * v for v in result.values())) or 1
    return {k: v / magnitude for k, v in result.items()}


def nearest(text):
    """TF-IDF cosine in a small sparse concept/character space. No confidence scale."""
    idf, rows = _index()
    query = _unit(_features(text), idf)
    best = max(
        (
            (sum(q * vector.get(k, 0) for k, q in query.items()), -i)
            for i, (_, _, _, vector) in enumerate(rows)
        ),
        default=(0, 0),
    )
    tag, out, form, _ = rows[-best[1]]
    return tag, out, form, best[0]


@lru_cache(maxsize=1)
def grammar():
    return [
        (tag, re.compile(re.sub(r"\{(\w+)\}", lambda m: f"(?P<{m[1]}>{SLOTS[m[1]]})", pattern)), target)
        for tag, pattern, target in EXTRA
    ]


def _match(text, tag, rendered, entities=None, method="slots"):
    return dict(
        original=text,
        simplified=rendered,
        status="matched",
        warnings=[],
        rule=tag,
        entities=entities or {},
        negated=bool(POLARITY.search(norm(text))),
        question="؟" in rendered,
        method=method,
    )


def candidate(text, context="", *, retrieval=True):
    """Construct a proposal. Never send or display unguarded retrieval to users."""
    base = analyze_legacy(text)
    base["method"] = "legacy"
    if base["status"] == "matched":
        return base
    body = text.strip().rstrip(".!؟?…۔ ").rstrip()
    if not body or re.search(r"[\u202a-\u202e\u2066-\u2069\r\n]", body):
        return base
    key, idx = _normalize(body)
    key = key.lower()
    mark = bool(re.search(r"[؟?]", text.strip()[len(body) :]))
    if key in {"شكد", "اشكد", "كم"} and context:
        fits = [(tag, target) for tag, pattern, target in CONTEXT if re.search(pattern, norm(context))]
        if len(fits) == 1:
            tag, output = fits[0]
            return _match(text, "context." + tag, output, method="previous_turn")
    if ". " in body:
        pieces = body.split(". ")
        if not mark and 2 <= len(pieces) <= 3 and not any("؟" in p or "?" in p for p in pieces):
            parts = [candidate(p, retrieval=retrieval) for p in pieces]
            for a in parts:
                for b in parts:
                    if (
                        a["negated"]
                        and not b["negated"]
                        and re.sub(r"^لا\s+", "", a["simplified"]) == b["simplified"]
                    ):
                        return base
            if all(p["status"] == "matched" and p["method"] != "retrieval" for p in parts):
                return _match(
                    text,
                    "sequence",
                    " ".join(p["simplified"] for p in parts),
                    {f"{i}.{k}": v for i, p in enumerate(parts) for k, v in p["entities"].items()},
                    "sequence",
                )
        return base
    for tag, pattern, target in grammar():
        m = pattern.fullmatch(key)
        if not m:
            continue
        if mark and not target.endswith("؟"):
            return base
        values = {k: body[idx[m.start(k)] : idx[m.end(k)]] for k, v in m.groupdict().items() if v}
        typed = {
            k: v for k, v in m.groupdict().items() if v and k in {"time", "date"} and v[0].isdigit()
        }
        if not _valid(typed):
            return base
        slots = dict(values)
        if "otherday" in slots:
            slots["day"] = slots["otherday"]
        if "weekday" in slots:
            slots["day"] = "ال" + slots["weekday"]
        if "day" in slots:
            slots["day"] = DAYS.get(norm(slots["day"]), slots["day"])
        slots["at"] = " الساعة " + slots["time"] if "time" in slots else ""
        slots["when"] = " " + slots["day"] if "day" in slots else ""
        return _match(text, tag, target.format(**slots), values)
    tag, out, form, score = nearest(text)
    if tag != "legacy" and signature(form) == signature(text) and score >= 0.75:
        if not mark or out.endswith("؟"):
            return _match(text, tag, out, method="intent")
    if retrieval and score >= 0.48:
        return _match(text, tag, out, method="retrieval")
    return base


def guarded(text, context=""):
    from ai.integrity import verify

    prediction = candidate(text, context)
    check = verify(text, prediction["simplified"], context)
    prediction.update(check)
    if not check["safe"]:
        prediction.update(simplified=text, rule=None, entities={}, warnings=check["issues"])
        if prediction["status"] == "matched":
            prediction["status"] = "review"
    return prediction
