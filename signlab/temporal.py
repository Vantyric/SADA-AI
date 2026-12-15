"""Two deliberately small, inspectable baselines for isolated sequences."""

import hashlib
import time
from collections import Counter

import numpy as np

from .store import approved_rows

UNKNOWN = "UNKNOWN"


def features(frames):
    rows = []
    for f in frames:
        hands = [f["left"], f["right"]]
        if not any(hands):
            continue
        row = []
        for group in hands:
            if group is None:
                row.extend([0.0] * 70)
                continue
            p = np.array(group)
            wrist = p[0]
            rel = (p - wrist) / max(np.linalg.norm(p[9] - wrist), 0.01)
            palm = np.cross(rel[5], rel[17])
            row.extend([1, *wrist, *rel.flatten(), *(palm / max(np.linalg.norm(palm), 1e-5))])
        body = f["body"]
        if body:
            b = np.array(body)
            centre = (b[11] + b[12]) / 2
            row.extend(((b[11:17] - centre) / max(0.01, np.linalg.norm(b[11] - b[12]))).flatten())
        else:
            row.extend([0.0] * 18)
        rows.append(row)
    if len(rows) < max(3, len(frames) * 0.5):
        return None
    return np.asarray(rows)[np.linspace(0, len(rows) - 1, min(32, len(rows)), dtype=int)]


def dtw(a, b):
    """Symmetric, bounded-length DTW with Euclidean frame costs."""
    cost = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
    dp = np.full((len(a) + 1, len(b) + 1), np.inf)
    dp[0, 0] = 0
    for i, j in np.ndindex(cost.shape):
        dp[i + 1, j + 1] = cost[i, j] + min(dp[i, j], dp[i, j + 1], dp[i + 1, j])
    return float(dp[-1, -1] * 2 / (len(a) + len(b)))


class Bank:
    def __init__(self, train, method):
        if method not in ("dtw", "centroid"):
            raise ValueError(method)
        self.method = method
        self.groups = {}
        for label, x in train:
            if label == UNKNOWN or x is None:
                raise ValueError("Unusable training example")
            self.groups.setdefault(label, []).append(x)
        if len(self.groups) < 2:
            raise ValueError("Need at least two approved training classes")
        self.centres = {k: np.mean([x.mean(axis=0) for x in v], axis=0) for k, v in self.groups.items()}

    def nearest(self, x):
        if x is None:
            return UNKNOWN, float("inf")
        if self.method == "dtw":
            scores = {k: min(dtw(x, y) for y in v) for k, v in self.groups.items()}
        else:
            scores = {k: float(np.linalg.norm(x.mean(axis=0) - y)) for k, y in self.centres.items()}
        best = min(scores.values())
        tied = sum(np.isclose(v, best) for v in scores.values()) > 1
        return (UNKNOWN if tied else min(scores, key=scores.get)), best

    def fit_gate(self, dev):
        scores = [(a, *self.nearest(x)) for a, x in dev]

        def loss(t):
            return sum(
                np.mean(
                    [int((p if d <= t else UNKNOWN) != a) for a, p, d in scores if (a == UNKNOWN) == u]
                )
                for u in [True, False]
            )

        if {a == UNKNOWN for a, _, _ in scores} != {True, False}:
            raise ValueError("Need development known and unknown examples")
        # Prefer the midpoint between neighboring distances. An observed
        # training boundary exactly at a known point rejects small variations.
        ordered = sorted({d for _, _, d in scores if np.isfinite(d)})
        thresholds = {-1.0}
        if ordered:
            thresholds.add(ordered[-1])
            thresholds.update((x + y) / 2 for x, y in zip(ordered[:-1], ordered[1:], strict=True))
        self.threshold = min(thresholds, key=lambda t: (loss(t), t))

    def predict(self, x):
        name, distance = self.nearest(x)
        return name if distance <= self.threshold else UNKNOWN


def metrics(pairs, classes):
    labels = [*sorted(classes), UNKNOWN]
    cm = np.zeros((len(labels), len(labels)), int)
    for gold, guess in pairs:
        cm[labels.index(gold), labels.index(guess)] += 1
    if not cm.sum(axis=1).all():
        raise ValueError("Need test examples for every known class and unknown")
    p = cm.diagonal() / np.maximum(1, cm.sum(axis=0))
    r = cm.diagonal() / cm.sum(axis=1)
    f = 2 * p * r / np.maximum(1e-12, p + r)
    return {
        "labels": labels,
        "confusion": cm.tolist(),
        "precision": p.tolist(),
        "recall": r.tolist(),
        "f1": f.tolist(),
        "macro_f1_known": float(f[:-1].mean()),
        "unknown_rejection": float(r[-1]),
    }


def _study(con):
    data = {s: [] for s in ("train", "dev", "test")}
    counts = {s: set() for s in data}
    fingerprints = {}
    vocabulary = {}
    conflicts = set()
    duplicate_split = 0
    unusable = Counter()
    for s, m, frames in approved_rows(con):
        sequence = features(frames)
        label = m["label"]
        counts[s].add(m["signer"])
        if sequence is None:
            unusable[s] += 1
        else:
            digest = hashlib.sha256(sequence.tobytes()).digest()
            if fingerprints.setdefault(digest, s) != s:
                duplicate_split += 1
        if label != UNKNOWN and vocabulary.setdefault(label, m["meaning"]) != m["meaning"]:
            conflicts.add(label)
        data[s].append((label, sequence))
    trained = {k for k, x in data["train"] if x is not None}
    pending = con.execute(
        "SELECT COUNT(*) FROM clips WHERE rejected = 0 AND (reviewer IS NULL OR specialist IS NULL)"
    ).fetchone()[0]
    gaps = {}
    for s in ("dev", "test"):
        observed = {k for k, x in data[s] if x is not None or k == UNKNOWN}
        gaps[s] = {
            "missing_known": len(trained - observed),
            "extra_known": len(observed - trained - {UNKNOWN}),
            "unknown_examples": sum(k == UNKNOWN for k, _ in data[s]),
            "unusable_known": sum(k != UNKNOWN and x is None for k, x in data[s]),
        }
    ready = (
        len(trained) >= 2
        and unusable["train"] == 0
        and not duplicate_split
        and not conflicts
        and all(
            g["missing_known"] == g["extra_known"] == g["unusable_known"] == 0
            and g["unknown_examples"] > 0
            for g in gaps.values()
        )
    )
    return data, {
        "samples": {k: len(v) for k, v in data.items()},
        "signers": {k: len(v) for k, v in counts.items()},
        "unusable_features": {k: unusable[k] for k in data},
        "known_train_classes": len(trained),
        "pending_review": pending,
        "cross_split_duplicates": duplicate_split,
        "conflicting_meanings": len(conflicts),
        "coverage_gaps": gaps,
        "ready_for_comparison": ready,
    }


def preflight(con):
    """Report study readiness using counts only. Never open a camera or fit a model."""
    return _study(con)[1]


def benchmark(con):
    data, result = _study(con)
    if result["cross_split_duplicates"]:
        raise ValueError("Duplicate features across dataset splits")
    if result["conflicting_meanings"]:
        raise ValueError("Conflict in reviewed meanings")
    if not result["ready_for_comparison"]:
        raise ValueError("Study is not ready. Inspect signlab preflight.")
    for method in ("centroid", "dtw"):
        bank = Bank(data["train"], method)
        if {k for k, x in data["dev"]} != set(bank.groups) | {UNKNOWN}:
            raise ValueError("Development set must cover each class and unknown")
        bank.fit_gate(data["dev"])
        start = time.perf_counter()
        pairs = [(k, bank.predict(x)) for k, x in data["test"]]
        elapsed = time.perf_counter() - start
        result[method] = metrics(pairs, bank.groups) | {
            "elapsed_s": elapsed,
            "threshold": bank.threshold,
        }
    return result
