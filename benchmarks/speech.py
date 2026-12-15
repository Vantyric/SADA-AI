"""Measure isolated speech configurations in fresh processes, retaining failed cases."""

import argparse
import hashlib
import json
import platform
import re
import resource
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

from ai.dialect import analyze_legacy as analyze
from ai.review import glossary
from ai.speech import Engine, decode
from benchmarks.synthesis import SENTENCES, synth, wav

SEED = 24122026
DEMO = "شْكُو مَاكُو"


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a):
        prev, row = row, [i + 1]
        for j, y in enumerate(b):
            row.append(min(row[-1] + 1, prev[j + 1] + 1, prev[j] + (x != y)))
    return row[-1]


def tokens(s):
    return re.findall(r"\w+", re.sub("[\u064b-\u065fـ]", "", s))


def metrics(rows):
    total_w = total_c = we = ce = 0
    for r in rows:
        a, b = map(tokens, (r["ref"], r["hyp"]))
        total_w += len(a)
        total_c += len("".join(a))
        we += distance(a, b)
        ce += distance("".join(a), "".join(b))
    ms = [r["ms"] for r in rows]
    return dict(
        n=len(ms),
        word_errors=we,
        ref_words=total_w,
        wer=round(we / total_w, 4),
        char_errors=ce,
        ref_chars=total_c,
        cer=round(ce / total_c, 4),
        p50_ms=round(float(np.percentile(ms, 50)), 2),
        p95_ms=round(float(np.percentile(ms, 95)), 2),
        empty=sum(not r["hyp"] for r in rows),
        exact=sum(tokens(r["hyp"]) == tokens(r["ref"]) for r in rows),
        supported_intent_hits=sum(r["same_rule"] is True for r in rows),
        supported_total=sum(r["same_rule"] is not None for r in rows),
    )


def run(name):
    rng = np.random.default_rng(SEED)
    rows = []
    t = perf_counter()
    hints = None
    if name == "hinted":
        hints = glossary()
    engine = Engine("small" if hints else name).load()
    init_ms = round((perf_counter() - t) * 1000, 2)
    prompt = synth(DEMO)
    example, warm = engine.transcribe(decode(wav(prompt)), hints=hints)
    for ref in SENTENCES:
        clean = synth(ref)
        noise = rng.normal(size=clean.shape).astype(np.float32)
        noisy = clean + noise * np.sqrt(np.mean(clean**2) / np.mean(noise**2) / 10)
        for condition, x in [("clean", clean), ("white10dB", noisy), ("fast", synth(ref, 190))]:
            data = wav(x)
            hyp, ms = engine.transcribe(decode(data), hints=hints)
            gold = analyze(ref)["rule"]
            rows.append(
                dict(
                    condition=condition,
                    ref=ref,
                    hyp=hyp,
                    ms=ms,
                    sha256=hashlib.sha256(data).hexdigest(),
                    same_rule=(gold == analyze(hyp)["rule"]) if gold else None,
                )
            )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1024**2 if sys.platform == "darwin" else 1024
    )
    return dict(
        engine=name,
        vocabulary_prompt=hints,
        precision=engine.precision,
        seed=SEED,
        platform=platform.system() + " " + platform.machine(),
        python=platform.python_version(),
        speech="eSpeak NG ar synthetic only",
        load_ms=init_ms,
        first_ms=warm,
        separate_warmup=dict(ref=DEMO, hyp=example, analysis=analyze(example)),
        peak_process_mib=round(peak, 2),
        overall=metrics(rows),
        conditions={
            c: metrics([r for r in rows if r["condition"] == c]) for c in ["clean", "white10dB", "fast"]
        },
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=["cpp", "small", "base", "hinted"])
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    result = run(args.model)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.model}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(args.model, result["overall"], result["separate_warmup"])
