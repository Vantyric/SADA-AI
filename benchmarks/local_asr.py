"""Compare local decoders on identical PCM. Both sets are synthetic, with disjoint phrases."""

import argparse
import hashlib
import json
import resource
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

from ai.acoustics import reduce_noise
from ai.local_engine import MLXSpeech
from ai.speech import Engine, decode
from benchmarks.hybrid import evaluate
from benchmarks.iq import clips, score
from benchmarks.synthesis import synth, wav
from benchmarks.transfer import CASES


def measure(engine, items, preprocess=lambda x: x):
    breakdown = []
    start = perf_counter()
    for condition, ref, data, entity in items:
        pcm = decode(data)
        one = perf_counter()
        hyp, _ = engine.transcribe(preprocess(pcm))
        ms = (perf_counter() - one) * 1000
        breakdown.append(
            {
                "ref": ref,
                "text": hyp,
                "ms": ms,
                "cost": 0,
                "condition": condition,
                "seconds": len(pcm) / 16000,
                "sha256": hashlib.sha256(data).hexdigest(),
                "entity": entity,
            }
        )
    pairs = [(r["ref"], r["text"]) for r in breakdown]
    scores = evaluate(breakdown, engine.name)
    scores["legacy"] = score(pairs, "legacy")
    scores["rtf"] = round(
        sum(r["ms"] for r in breakdown) / 1000 / sum(r["seconds"] for r in breakdown), 4
    )
    scores["elapsed_s"] = round(perf_counter() - start, 3)
    entities = [r["entity"] in r["text"] for r in breakdown if r["entity"]]
    scores["named_entity_matches"] = sum(entities)
    scores["named_entity_total"] = len(entities)
    return {"metrics": scores, "rows": breakdown}


def run(profile):
    if profile == "mlx-large-q4":
        engine = MLXSpeech(name=profile)
    elif profile.startswith("mlx-q4"):
        engine = MLXSpeech(gated=profile == "mlx-q4-vad")
    elif profile == "iraqi-small":
        from faster_whisper import WhisperModel

        engine = Engine("small", "mps")
        engine.profile = "balanced"
        engine.name = "otozz-iraqi-small"
        engine.model = WhisperModel(
            str(Path("private/iraqi-ct2").resolve()),
            device="mps",
            compute_type="float32",
            cpu_threads=6,
            local_files_only=True,
        )
    else:
        name = {"cpu-turbo": "turbo", "mps-medium": "medium", "cpu-cpp": "cpp"}.get(profile, "small")
        engine = Engine(name, "mps" if profile.startswith("mps") else "cpu")
        if profile.startswith("mps"):
            engine.profile = "balanced"
    frozen = list(clips())
    reference = json.loads(Path("reports/small.json").read_text())["rows"]
    for (_kind, ref, data), old in zip(frozen, reference, strict=True):
        if hashlib.sha256(data).hexdigest() != old["sha256"] or ref != old["ref"]:
            raise ValueError("Historical audio hashes must match")
    transfer = [("synthetic-transfer", ref, wav(synth(ref)), entity) for ref, entity in CASES]
    if {x[1] for x in frozen} & {x[1] for x in transfer}:
        raise ValueError("Sentence overlap with the transfer set")
    start = perf_counter()
    engine.load()
    engine.transcribe(decode(Path("private/demo.wav").read_bytes()))
    warm = perf_counter() - start
    prep = reduce_noise if profile == "mps-denoise" else lambda x: x
    paired = measure(engine, [(*x, "") for x in frozen], prep)
    longer = measure(engine, transfer, prep)
    noise = np.random.default_rng(9411).normal(0, 0.035, 32000).astype(np.float32)
    nonspeech = {k: engine.transcribe(a)[0] for k, a in [("silence", noise * 0), ("noise", noise)]}
    return {
        "profile": profile,
        "model": engine.name,
        "device": engine.device,
        "initialization_and_warmup_s": round(warm, 3),
        "rss_peak_mib": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            / (1048576 if sys.platform == "darwin" else 1024),
            1,
        ),
        "paired_synthetic": paired,
        "transfer_synthetic": longer,
        "non_speech": nonspeech,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "profile",
        choices=(
            "mps",
            "mps-medium",
            "mps-denoise",
            "cpu-small",
            "cpu-turbo",
            "cpu-cpp",
            "mlx-q4",
            "mlx-q4-vad",
            "mlx-large-q4",
            "iraqi-small",
        ),
    )
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.profile)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {s: v if not isinstance(v, dict) else v.get("metrics", v) for s, v in result.items()},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
