"""Frozen speech proxy, never passed as a prompt. Results are not natural speech."""

import json
from pathlib import Path

from ai.decoding import transcribe
from ai.speech import Engine, decode
from benchmarks.iq import normalize, score
from benchmarks.synthesis import synth, wav

CASES = [
    ("انا ما راح اروح للبصرة اليوم", "البصرة"),
    ("لا تتصل بعلي هسه", "علي"),
    ("ما عندي خمسة دنانير", ""),
    ("موعدي مو يوم الجمعة", ""),
    ("أرجوك اكتبلي الرقم على ورقة", ""),
    ("رنا تنتظر بالبصرة ساعة", "رنا"),
    ("هذا رقم سبعة مو رقم تسعة", ""),
    ("اتصل بمريم بعد المحاضرة", "مريم"),
    ("أريد ثلاثة دفاتر من السوق", ""),
    ("المبلغ ألف دينار عراقي", ""),
    ("وصل حسن إلى الموصل صباحا", "حسن"),
    ("الساعة عشرة راح تبدي المحاضرة", ""),
]


def features(s):
    s = normalize(s)
    return [
        [t for t in s.split() if t in group]
        for group in (("لا", "مو", "ما"), ("خمسة", "سبعة", "تسعة", "ثلاثة", "الف", "عشرة"))
    ]


def main():
    samples = [decode(wav(synth(s))) for s, _ in CASES]
    out = {}
    for mode, device in [("legacy", "cpu"), ("balanced", "mps")]:
        engine = Engine("small", device).load()
        rows = [(s, transcribe(engine.model, x, mode)) for (s, _), x in zip(CASES, samples, strict=True)]
        res = {key: score(rows, key) for key in ["raw", "normalized", "legacy"]}
        for i, k in enumerate(["negation", "word_numbers"]):
            hits = [features(a)[i] == features(b)[i] for a, b in rows if features(a)[i]]
            res[k] = [sum(hits), len(hits)]
        entities = [
            normalize(e) in normalize(b) for (_, e), (_, b) in zip(CASES, rows, strict=True) if e
        ]
        res["entity_substring"] = [sum(entities), len(entities)]
        res["rows"] = rows
        out[mode] = res
    Path("reports/v2/transfer.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
