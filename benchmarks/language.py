"""Frozen v0.2 development challenge, integrity ablation and stress test.

Never pass held-out material to this script. Rows used here are public development
examples within this private repository, including examples used to author rules.
"""

import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from ai.dialect import analyze, analyze_legacy
from ai.integrity import verify
from ai.language import EXTRA, SEEDS, candidate, nearest
from benchmarks.dialect import _metrics, challenge, lexical, normalized

_DATA = Path(__file__).resolve().parents[1] / "datasets/sada-iq"

# Developer-authored pairs: correct expected rendering and a deliberate substitution.
MUTATIONS = [
    ("negation", "ما أگدر أجي باچر", "لا أستطيع الحضور غداً.", "أستطيع الحضور غداً."),
    ("negation", "أريد مي", "أريد ماءً.", "لا أريد ماءً."),
    ("negation", "ماكو نت", "لا يوجد اتصال بالإنترنت.", "يوجد اتصال بالإنترنت."),
    ("negation", "موعدي مو اليوم", "موعدي ليس اليوم.", "موعدي اليوم."),
    ("number", "عندي ألف دينار", "لدي ألف دينار.", "لدي ألفين دينار."),
    ("number", "وياي خمسة آلاف دينار", "لدي خمسة آلاف دينار.", "لدي خمسون ألف دينار."),
    ("number", "سعرها ٤٥٠٠ دينار", "ثمنها ٤٥٠٠ دينار.", "ثمنها ٤٥٠ دينار."),
    ("number", "عندي 250 دينار", "لدي 250 دينار.", "لدي 2500 دينار."),
    ("money", "عندي عشرة دولارات", "لدي عشرة دولارات.", "لدي عشرة دنانير."),
    ("money", "دفعت ألف دينار", "دفعت ألف دينار.", "دفعت ألف دولار."),
    ("place", "أريد أروح النجف", "أريد الذهاب إلى النجف.", "أريد الذهاب إلى بغداد."),
    ("place", "آني في الموصل", "أنا في الموصل.", "أنا في أربيل."),
    ("person", "وين صفاء؟", "أين صفاء؟", "أين محمد؟"),
    ("person", "شلونك يا علي؟", "كيف حالك يا علي؟", "كيف حالك يا خالد؟"),
    ("time", "موعدي يوم ٢٢/١٢/٢٠٢٦", "موعدي بتاريخ ٢٢/١٢/٢٠٢٦.", "موعدي بتاريخ ٢٣/١٢/٢٠٢٦."),
    ("time", "موعدي الساعة ٨:٣٠", "لدي موعد الساعة ٨:٣٠.", "لدي موعد الساعة ٨:٠٣."),
    ("time", "باچر تعال يمي", "تعال إليّ غداً.", "تعال إليّ اليوم."),
    ("intent", "دزلي رسالة", "أرسل لي رسالة.", "احذف الرسالة."),
    ("intent", "أريد أروح بغداد", "أريد الذهاب إلى بغداد.", "أريد مغادرة بغداد."),
    ("content", "دزلي ملف PDF", "أرسل لي ملف PDF.", "أرسل لي ملف PDF وملف Word."),
    ("content", "عيني اليمنى توجعني", "أشعر بألم في عيني اليمنى.", "أشعر بألم في عيني."),
    ("question", "أگدر أجي؟", "هل أستطيع الحضور؟", "أستطيع الحضور."),
]

# Independently written same-intent alternatives test over-rejection.
PARAPHRASES = [
    ("عندي ألف دينار", "أملك ألف دينار."),
    ("ما أگدر أجي", "لا أقدر على الحضور."),
    ("باچر تعال يمي", "تعال إلي غداً"),
    ("دير بالك", "احذر."),
    ("موعدي الساعة ٩", "لدي موعد الساعة 9."),
    ("وين علي", "أين علي؟"),
    ("شلونك عيني", "كيف حالك"),
    ("ماكو ماي", "الماء غير موجود."),
]


def stress():
    samples = []
    for field, source, correct, altered in MUTATIONS:
        control = verify(source, correct)
        checked = verify(source, altered)
        samples.append(
            dict(
                field=field,
                control_ok=control["safe"],
                blocked=not checked["safe"],
                classified=field in checked["flags"],
                flags=checked["flags"],
            )
        )
    alternates = [verify(source, out)["safe"] for source, out in PARAPHRASES]
    return {
        "pairs": len(samples),
        "unsafe_without_gate": len(samples),
        "unsafe_with_gate": sum(not row["blocked"] for row in samples),
        "detected_expected_field": sum(row["classified"] for row in samples),
        "accepted_canonical": sum(row["control_ok"] for row in samples),
        "accepted_other_valid": sum(alternates),
        "other_valid_total": len(alternates),
        "rows": samples,
    }


def _emit(frame):
    return frame["simplified"] if frame["status"] == "matched" else "ABSTAIN"


def _similarity(text):
    _, out, _, score = nearest(text)
    return out if score >= 0.48 else "ABSTAIN"


def run():
    rows = challenge()
    systems = {}
    errors = {}
    for method, predict in (
        ("lexical", lexical),
        ("legacy", lambda x: _emit(analyze_legacy(x))),
        ("concept_tfidf", _similarity),
        ("hybrid_unguarded", lambda x: _emit(candidate(x))),
        ("hybrid", lambda x: _emit(analyze(x))),
    ):
        triples = [(r["original"], r["reference"], predict(r["original"])) for r in rows]
        systems[method] = _metrics(triples)
        errors[method] = [
            i for i, (_, ref, out) in enumerate(triples, 1) if normalized(ref) != normalized(out)
        ]
    time_ms = []
    for _ in range(5):
        for row in rows:
            start = perf_counter_ns()
            analyze(row["original"])
            time_ms.append((perf_counter_ns() - start) / 1e6)
    return {
        "version": "0.2",
        "scope": "synthetic development only, includes overlapping rules and seeds",
        "files": {
            f: hashlib.sha256((_DATA / f).read_bytes()).hexdigest()
            for f in ("challenge.tsv", "lexicon.json", "concepts.json", "intent-seeds.json")
        },
        "rows": len(rows),
        "extra_patterns": len(EXTRA),
        "extra_intents": len(SEEDS),
        "extra_seed_phrases": sum(len(forms) for _, _, forms in SEEDS),
        "systems": systems,
        "error_row_ids_1based": errors,
        "hybrid_methods": dict(Counter(analyze(r["original"])["method"] for r in rows)),
        "warm_ms": {
            "n": len(time_ms),
            "p50": round(statistics.median(time_ms), 4),
            "p95": round(sorted(time_ms)[math.ceil(0.95 * len(time_ms)) - 1], 4),
        },
        "mutations": stress(),
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
