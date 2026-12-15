"""Prepare a synthetic dialect LoRA experiment and evaluate a disjoint reserve."""

import argparse
import hashlib
import json
import resource
import sys
from pathlib import Path
from time import perf_counter

from ai.dialect import analyze, examples
from ai.integrity import normalized, verify
from ai.language import SEEDS
from ai.local_engine import LocalText, local_messages
from benchmarks.frozen import key

HOLDOUT = Path("datasets/evaluation/frozen.tsv")


def prepare(folder):
    held = {key(line.split("\t")[0]) for line in HOLDOUT.read_text().splitlines() if line}
    corpus = [(r["original"], r["simplified"]) for r in examples()]
    corpus.extend((x, expected) for _, expected, forms in SEEDS for x in forms)
    dedupe = {}
    contested = set()
    for x, y in corpus:
        ident = key(x)
        if ident in held:
            continue
        cached = dedupe.setdefault(ident, (x, y))
        if normalized(cached[1]) != normalized(y):
            contested.add(ident)
    data = {"train": [], "valid": []}
    for ident, (x, y) in sorted(dedupe.items()):
        if ident in contested:
            continue
        # Group by meaning so variants of an identical answer do not span splits.
        split = "valid" if hashlib.sha256(normalized(y).encode()).digest()[0] % 5 == 0 else "train"
        data[split].append((x, y))
    folder.mkdir(parents=True, exist_ok=True)
    for split, rows in data.items():
        with (folder / f"{split}.jsonl").open("w", encoding="utf-8") as f:
            for x, y in rows:
                example = {"messages": [*local_messages(x), {"role": "assistant", "content": y}]}
                f.write(json.dumps(example, ensure_ascii=False) + "\n")
    assert not {key(x) for x, _ in data["train"]} & held
    assert not {normalized(y) for _, y in data["train"]} & {normalized(y) for _, y in data["valid"]}
    return {k: len(v) for k, v in data.items()} | {
        "contested": len(contested),
        "excluded_holdout_phrases": len(held),
        "human_recordings": 0,
        "grouping": "normalized expected answer",
    }


def evaluate(adapter=None):
    reviewer = LocalText(enabled=True)
    if not reviewer.available:
        raise ValueError("Set up MLX and its verified Qwen weights")
    if adapter is not None:
        from mlx_lm import load

        reviewer._model = load(str(Path("models/mlx-qwen15-q4").resolve()), adapter_path=str(adapter))
    source = [line.split("\t") for line in HOLDOUT.read_text().splitlines() if line]
    training_candidates = {key(r["original"]) for r in examples()}
    training_candidates.update(key(x) for _, _, forms in SEEDS for x in forms)
    rows = []
    for x, expected, *_ in source:
        if key(x) in training_candidates:
            continue
        start = perf_counter()
        try:
            proposal = reviewer.propose(x)
        except (OSError, RuntimeError, ValueError, KeyError):
            proposal = ""
        local = analyze(x)
        reviewed = verify(x, proposal)
        rows.append(
            {
                "phrase": x,
                "expected": expected,
                "proposal": proposal,
                "guard_allowed": reviewed["safe"],
                "baseline": local["simplified"] if local["safe"] else "ABSTAIN",
                "ms": round((perf_counter() - start) * 1000, 2),
            }
        )
    grade = lambda answer, expected: normalized(answer) == normalized(expected)  # noqa: E731
    return {
        "scope": "authored probes; excludes exact keys from examples and seeded variants",
        "holdout": len(rows),
        "base_rules_match": sum(grade(r["baseline"], r["expected"]) for r in rows),
        "model_raw_match": sum(grade(r["proposal"], r["expected"]) for r in rows),
        "model_guard_allowed": sum(r["guard_allowed"] for r in rows),
        "model_guarded_match": sum(
            grade(r["proposal"] if r["guard_allowed"] else r["baseline"], r["expected"]) for r in rows
        ),
        "rss_peak_mib": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            / (1048576 if sys.platform == "darwin" else 1024),
            1,
        ),
        "rows": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepare", type=Path)
    p.add_argument("--adapter", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    result = prepare(args.prepare) if args.prepare else evaluate(args.adapter)
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, ensure_ascii=False))
