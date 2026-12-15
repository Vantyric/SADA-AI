"""Optional CPU temporal model. No camera, downloads, or identification."""

import numpy as np

from .temporal import UNKNOWN, _study, metrics


def _matrix(sequence, width):
    if sequence is None:
        return np.zeros((32, width), dtype=np.float32)
    indices = np.linspace(0, len(sequence) - 1, 32, dtype=int)
    return sequence[indices].astype(np.float32)


def fit_and_measure(data, *, epochs=24, seed=57):
    import torch
    from torch import nn

    torch.manual_seed(seed)
    labels = sorted({k for k, _ in data["train"]})
    if len(labels) < 2 or UNKNOWN in labels:
        raise ValueError("Need approved training classes")
    if any(x is None for _, x in data["train"]):
        raise ValueError("Missing training landmarks")
    width = data["train"][0][1].shape[1]
    classes = {v: i for i, v in enumerate(labels)}

    class TemporalNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv1d(width, 24, 5, padding=2),
                nn.ReLU(),
                nn.Conv1d(24, 32, 3, padding=1),
                nn.ReLU(),
                nn.AdaptiveAvgPool1d(4),
                nn.Flatten(),
                nn.Linear(128, len(labels)),
            )

        def forward(self, frames):
            return self.net(frames.transpose(1, 2))

    def tensor(batch):
        return torch.from_numpy(np.stack([_matrix(frames, width) for _, frames in batch]))

    x = tensor(data["train"])
    mean, std = x.mean((0, 1)), x.std((0, 1), unbiased=False).clamp(min=0.02)
    x = (x - mean) / std
    y = torch.tensor([classes[k] for k, _ in data["train"]])
    model = TemporalNet().cpu()
    opt = torch.optim.AdamW(model.parameters(), lr=0.004)
    losses = []
    for _ in range(epochs):
        order = torch.randperm(len(y))
        loss_sum = 0.0
        for take in order.split(16):
            opt.zero_grad()
            loss = nn.functional.cross_entropy(model(x[take]), y[take])
            loss.backward()
            opt.step()
            loss_sum += float(loss.detach()) * len(take)
        losses.append(loss_sum / len(y))

    model.eval()

    @torch.no_grad()
    def observations(rows):
        out = torch.softmax(model((tensor(rows) - mean) / std), dim=1)
        p, indices = out.max(dim=1)
        return [
            (gold, labels[int(index)] if features is not None else UNKNOWN, float(prob))
            for (gold, features), index, prob in zip(rows, indices, p, strict=True)
        ]

    dev = observations(data["dev"])
    if not any(gold == UNKNOWN for gold, _, _ in dev) or not any(gold != UNKNOWN for gold, _, _ in dev):
        raise ValueError("Development must include unknown and known sequences")
    candidates = sorted({p for _, _, p in dev})
    thresholds = [0.0, 1.0] + [(a + b) / 2 for a, b in zip(candidates[:-1], candidates[1:], strict=True)]

    def gated(label, prob, threshold):
        return label if prob >= threshold else UNKNOWN

    def dev_loss(threshold):
        return sum(
            np.mean(
                [
                    (gated(name, prob, threshold) != gold)
                    for gold, name, prob in dev
                    if (gold == UNKNOWN) == is_unknown
                ]
            )
            for is_unknown in (True, False)
        )

    threshold = min(thresholds, key=lambda x: (dev_loss(x), -x))
    test = observations(data["test"])
    result = metrics([(gold, gated(name, p, threshold)) for gold, name, p in test], labels)
    return {
        **result,
        "threshold": threshold,
        "cpu": True,
        "epochs": epochs,
        "loss_first": losses[0],
        "loss_last": losses[-1],
        "counts": {k: len(v) for k, v in data.items()},
    }


def from_vault(connection):
    data, status = _study(connection)
    if not status["ready_for_comparison"]:
        raise ValueError("Run signlab preflight first")
    return fit_and_measure(data)


def synthetic():
    rng = np.random.default_rng(50305)
    data = {}
    for split in ("train", "dev", "test"):
        count = 40 if split == "train" else 20
        labels = ["SYNTH_X", "SYNTH_Y"] + ([] if split == "train" else [UNKNOWN])
        entries = []
        for i, label in enumerate(labels):
            for n in range(count):
                # Distinct synthetic source groups and noise draws. These are not sign classes.
                time = np.linspace(0, 1, 32, dtype=np.float32)
                rows = rng.normal(0, 0.05, (32, 6)).astype(np.float32)
                rows += rng.uniform(-0.06, 0.06, (1, 6)).astype(np.float32)
                if label == UNKNOWN:
                    rows[:, :2] += np.sin(4 * np.pi * time)[:, None] * 0.42
                else:
                    rows[:, i] += (0.8 + 0.03 * n) * time
                    rows[:, 1 - i] -= 0.2 * time
                entries.append((label, rows))
        data[split] = entries
    return data


if __name__ == "__main__":
    import json

    print(json.dumps(fit_and_measure(synthetic()), indent=2, allow_nan=False))
