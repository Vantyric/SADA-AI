"""Laboratory acoustic probes, not recordings or estimates of household performance."""

import json
from pathlib import Path

import numpy as np

from ai.awareness import scores
from ai.speech import RATE


def run():
    t = np.arange(RATE * 2) / RATE
    rows = []
    rng = np.random.default_rng(1501)
    for i in range(10):
        f = 395 + i * 12
        quiet = np.zeros_like(t)
        noise = rng.normal(size=len(t))

        def tone(frequency):
            return np.sin(2 * np.pi * frequency * t)

        bell = 0.4 * (tone(f) * np.exp(-4 * t) + tone(f * 0.8) * (t > 0.7) * np.exp(-4 * (t - 0.7)))
        knock = noise * np.exp(-60 * (t % 0.6)) * 0.25
        phone = 0.3 * (tone(f) + tone(f * 1.12)) * (np.sin(2 * np.pi * t * 3) > 0)
        for goal, x in [
            ("none", noise * 0.025),
            ("none", tone(f) * 0.05),
            ("bell", bell),
            ("knock", knock),
            ("phone", phone),
        ]:
            s = scores(x)
            got = max(s, key=s.get)
            rows.append(dict(target=goal, prediction=got if s[got] >= 0.35 else "none", score=s[got]))
    false = sum(r["target"] == "none" and r["prediction"] != "none" for r in rows)
    missed = sum(r["target"] != "none" and r["prediction"] != r["target"] for r in rows)
    return dict(
        model="yamnet",
        threshold=0.35,
        negative_windows=20,
        false=false,
        positive_proxies=30,
        missed_or_wrong=missed,
        silence=scores(quiet),
        rows=rows,
    )


if __name__ == "__main__":
    Path("reports/v2/sound.json").write_text(json.dumps(run(), indent=2) + "\n")
