"""Run with python -m benchmarks.dialect. No downloads, ASR or private data."""

import csv
import hashlib
import json
import math
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from ai.dialect import analyze_legacy as analyze
from ai.dialect import examples

_ROOT = Path(__file__).resolve().parents[1]
_DATA = _ROOT / "datasets/sada-iq/challenge.tsv"
_DICTIONARY = {
    "شلونك": "كيف حالك",
    "شلونج": "كيف حالك",
    "شكو": "ماذا يوجد",
    "ماكو": "لا يوجد",
    "دير": "أدر",
    "بالك": "بالك",
    "باچر": "غداً",
    "باجر": "غداً",
    "يمي": "إليّ",
    "مي": "ماءً",
    "ماي": "ماءً",
    "ما": "لا",
    "أگدر": "أستطيع",
    "أكدر": "أستطيع",
    "أجي": "الحضور",
    "أكو": "يوجد",
    "مو": "ليس",
    "شكد": "كم",
    "وين": "أين",
    "عندي": "لدي",
    "وياي": "لدي",
    "شوكت": "متى",
    "يمتى": "متى",
    "آني": "أنا",
    "الحچي": "الكلام",
    "الحجي": "الكلام",
    "تعال": "تعال",
    "أروح": "الذهاب",
    "هسة": "الآن",
    "هسه": "الآن",
    "احچي": "تحدث",
    "احجي": "تحدث",
    "دزلي": "أرسل لي",
    "دز": "أرسل",
    "أريد": "أريد",
    "عيد": "أعد",
    "هاي": "هذا الشيء",
}
_ABSTAIN = "ABSTAIN"


def challenge():
    with _DATA.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def normalized(text):
    # Ignore spacing, trailing punctuation and diacritics only. Keep numeric separators.
    return " ".join(re.sub(r"[\u064b-\u065fـ]", "", text).split()).rstrip(".!؟?")


def lexical(text):
    return " ".join(_DICTIONARY.get(w, w) for w in text.rstrip(".!؟?").split())


def _vector(text):
    text = " " + normalized(text) + " "
    counts = Counter(text[i : i + 3] for i in range(len(text) - 2))
    norm = math.sqrt(sum(v * v for v in counts.values()))
    return {k: v / norm for k, v in counts.items()}


def retriever():
    vectors = [(_vector(e["original"]), e["simplified"]) for e in examples()]

    def predict(text):
        query = _vector(text)
        scores = [sum(v * query.get(k, 0) for k, v in vec.items()) for vec, _ in vectors]
        best = max(scores)
        return vectors[scores.index(best)][1] if best >= 0.5 else _ABSTAIN

    return predict


def contextual(text):
    result = analyze(text)
    return result["simplified"] if result["status"] == "matched" else _ABSTAIN


def _metrics(predictions):
    # Confusion matrix for the decision to emit. A wrong paraphrase is counted
    # separately in exact-match, even if emitting was an appropriate decision.
    tp = fp = tn = fn = exact = changed_numbers = 0
    for source, ref, output in predictions:
        if ref == _ABSTAIN:
            if output == _ABSTAIN:
                tn += 1
            else:
                fp += 1
        elif output == _ABSTAIN:
            fn += 1
        else:
            tp += 1
            exact += normalized(ref) == normalized(output)
        if output != _ABSTAIN:
            changed_numbers += re.findall(r"\d+", source) != re.findall(r"\d+", output)

    def ratio(a, b):
        return round(a / b, 4) if b else None

    return {
        "exact": exact,
        "answerable": tp + fn,
        "exact_rate": ratio(exact, tp + fn),
        "emitted": tp + fp,
        "exact_per_emission": ratio(exact, tp + fp),
        "changed_numbers": changed_numbers,
        "decision_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "emit_precision": ratio(tp, tp + fp),
        "emit_recall": ratio(tp, tp + fn),
        "decision_macro_f1": round((tp / (2 * tp + fp + fn) + tn / (2 * tn + fp + fn)), 4)
        if (tp + fn) and (tn + fp)
        else None,
        "abstention_recall": ratio(tn, tn + fp),
    }


def run():
    rows = challenge()
    result = {
        "dataset": "SADA-IQ synthetic text regression v0.1",
        "rows": len(rows),
        "sha256": hashlib.sha256(_DATA.read_bytes()).hexdigest(),
        "retrieval_seed_size": len(examples()),
        "systems": {},
    }
    for name, model in (
        ("lexical", lexical),
        ("trigram_1nn", retriever()),
        ("contextual", contextual),
    ):
        triples = [(r["original"], r["reference"], model(r["original"])) for r in rows]
        result["systems"][name] = _metrics(triples)
        if name == "contextual":
            result["groups"] = {
                group: _metrics([t for r, t in zip(rows, triples, strict=True) if r["group"] == group])
                for group in sorted({row["group"] for row in rows})
            }
            result["misses"] = [s for s, r, p in triples if normalized(r) != normalized(p)]
    # Warm CPU-only engine, no file access, service, network or UI in timings.
    elapsed = []
    for _ in range(10):
        for row in rows:
            start = time.perf_counter_ns()
            analyze(row["original"])
            elapsed.append((time.perf_counter_ns() - start) / 1e6)
    result["contextual_latency_ms"] = {
        "calls": len(elapsed),
        "p50": round(statistics.median(elapsed), 4),
        "p95": round(sorted(elapsed)[math.ceil(0.95 * len(elapsed)) - 1], 4),
    }
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
