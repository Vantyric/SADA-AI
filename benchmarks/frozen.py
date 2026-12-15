"""One-off synthetic transfer check. Remove overlaps with all known development inputs."""

import hashlib
import json
import re
import sys
from pathlib import Path

from ai.dialect import examples
from ai.language import SEEDS, guarded, nearest
from benchmarks.dialect import _metrics, challenge, contextual, lexical


def key(x):
    return re.sub(r"[^\w]", "", x).replace("أ", "ا").casefold()


def selective(x):
    row = guarded(x)
    return row["simplified"] if row["status"] == "matched" else "ABSTAIN"


def evaluate():
    frozen = Path("datasets/evaluation/frozen.tsv")
    assert (
        hashlib.sha256(frozen.read_bytes()).hexdigest()
        == json.loads(Path("reports/v2/audit.json").read_text())["frozen_sha256"]
    )
    seen = {key(i["original"]) for i in challenge() + examples()}
    seen.update(key(f) for _, _, forms in SEEDS for f in forms)
    seen.update(
        key(t)
        for _, forms, _ in json.loads(Path("datasets/sada-iq/lexicon.json").read_text())
        for t in forms
    )
    raw = [x.split("\t") for x in frozen.read_text().splitlines()]
    selected = [r for r in raw if key(r[0]) not in seen]
    results = {}
    for name, system in [
        ("lexical", lexical),
        ("legacy", contextual),
        ("concept_retrieval", lambda s: nearest(s)[1]),
        ("hybrid", selective),
    ]:
        predictions = [(x, y, system(x)) for x, y in selected]
        results[name] = _metrics(predictions)
    return {
        "type": "new synthetic prompts, unblinded after code freeze, overlapping templates possible",
        "draft": len(raw),
        "excluded": [x for x, _ in raw if key(x) in seen],
        "evaluated": len(selected),
        "systems": results,
        "hybrid_predictions": predictions,
    }


if __name__ == "__main__":
    r = evaluate()
    Path(sys.argv[1] if len(sys.argv) > 1 else "reports/v2/frozen.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        r["evaluated"],
        r["excluded"],
        [(k, v["exact"], v["decision_matrix"]) for k, v in r["systems"].items()],
    )
