"""Paired, local, synthetic diagnostic. Never use the natural holdout to select a profile."""

import hashlib
import json
import re
import resource
import sys
import time
import tomllib
import unicodedata as ud
from pathlib import Path

import numpy as np

from ai.decoding import transcribe
from ai.dialect import analyze_legacy
from ai.speech import Engine, decode
from benchmarks.speech import DEMO, SEED, SENTENCES, distance, synth, tokens, wav


def normalize(text):
    # Preserve hamza on waw/ya, Iraqi phonemic consonants, dates, money and negation.
    text = ud.normalize("NFC", text).translate(str.maketrans("إأآٱ", "اااا"))
    text = "".join(
        str(ud.decimal(c)) if c.isdecimal() else c for c in text if ud.category(c) != "Mn" and c != "ـ"
    )
    return " ".join(re.findall(r"[-+]?\d+(?:[.,:/٬٫-]\d+)*|[^\W\d_]+", text))


def score(pairs, style):
    def units(x):
        if style == "legacy":
            return tokens(x)
        if style == "raw":
            return x.split()
        x = normalize(x)
        if style == "sensitivity":
            x = x.translate(str.maketrans("گچ", "كج"))
        return x.split()

    w = c = n = m = 0
    for a, b in pairs:
        i, j = units(a), units(b)
        w += distance(i, j)
        n += len(i)
        i, j = "".join(i), "".join(j)
        c += distance(i, j)
        m += len(i)
    return {
        "wer": round(w / n, 5) if n else None,
        "cer": round(c / m, 5) if m else None,
        "words": n,
        "word_edits": w,
        "characters": m,
        "character_edits": c,
    }


def clips():
    synth(DEMO)
    rng = np.random.default_rng(SEED)
    for text in SENTENCES:
        clean = synth(text)
        n = rng.normal(size=clean.shape).astype(np.float32)
        noisy = clean + n * np.sqrt(np.mean(clean**2) / np.mean(n**2) / 10)
        for cond, x in [("clean", clean), ("white10dB", noisy), ("fast", synth(text, 190))]:
            yield cond, text, wav(x)


def run(mode):
    name = "turbo" if mode == "turbo" else "small"
    start = time.perf_counter()
    model = Engine(name, "mps" if mode in ("metal", "balanced") else "cpu").load().model
    init = time.perf_counter() - start
    baseline = json.loads(Path("reports/small.json").read_text())["rows"]
    rows = []
    transcribe(model, decode(Path("private/demo.wav").read_bytes()), mode)
    start_cpu = time.process_time()
    start_wall = time.perf_counter()
    for saved, (condition, ref, data) in zip(baseline, clips(), strict=True):
        h = hashlib.sha256(data).hexdigest()
        if h != saved["sha256"] or ref != saved["ref"]:
            raise ValueError("Reproduction mismatch, do not combine different audio")
        x = decode(data)
        t = time.perf_counter()
        hyp = transcribe(model, x, mode)
        ms = (time.perf_counter() - t) * 1000
        rule = analyze_legacy(ref)["rule"]
        rows.append(
            dict(
                ref=ref,
                hyp=hyp,
                ms=round(ms, 2),
                seconds=len(x) / 16000,
                sha256=h,
                condition=condition,
                same_rule=rule == analyze_legacy(hyp)["rule"] if rule else None,
            )
        )
    cpu = (time.process_time() - start_cpu) / (time.perf_counter() - start_wall)
    times = [r["ms"] for r in rows]
    pairs = [(r["ref"], r["hyp"]) for r in rows]
    keys = [r["same_rule"] for r in rows if r["same_rule"] is not None]
    tests = {}
    for cond, x in [
        ("silence", np.zeros(48000, dtype=np.float32)),
        ("noise", np.random.default_rng(SEED).normal(0, 0.1, 48000).astype("float32")),
    ]:
        tests[cond] = transcribe(model, x, mode)
    return dict(
        model=name,
        profile=mode,
        version=tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"],
        data="synthetic eSpeak NG, paired development",
        seed=SEED,
        date=time.strftime("%Y-%m-%d"),
        n=len(rows),
        init_s=round(init, 3),
        scores={s: score(pairs, s) for s in ("legacy", "raw", "normalized", "sensitivity")},
        rtf=round(sum(times) / 1000 / sum(r["seconds"] for r in rows), 4),
        mean_cpu_cores=round(cpu, 2),
        peak_mib=round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            / (1048576 if sys.platform == "darwin" else 1024),
            1,
        ),
        p50=round(float(np.percentile(times, 50)), 2),
        p95=round(float(np.percentile(times, 95)), 2),
        intent=[sum(keys), len(keys)],
        negation=[sum(analyze_legacy(b)["negated"] for a, b in pairs if a.startswith("ما ")), 3],
        spurious_digit_clips=sum(bool(re.search(r"\d", b)) for _, b in pairs),
        non_speech=tests,
        rows=rows,
    )


if __name__ == "__main__":
    mode = sys.argv[1]
    result = run(mode)
    Path(sys.argv[2] if len(sys.argv) > 2 else "reports/v2/asr-" + mode + ".json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        mode,
        result["scores"]["legacy"],
        result["intent"],
        result["p50"],
        result["non_speech"],
        flush=True,
    )
