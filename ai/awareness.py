"""Optional YAMNet adapter. No audio, history or scores persisted by the service."""

import threading

import numpy as np

from scripts.fetch import MANIFEST, ROOT, matches

LABELS = {
    "bell": [349],
    "knock": [353],
    "phone": [384, 385],
    "baby": [20],
    "horn": [302, 312],
    "siren": [390, 317, 318, 319],
    "oven": [362],
}
_lock = threading.Lock()
_session = None


def ready():
    return all((ROOT / "yamnet" / name).is_file() for name in MANIFEST["yamnet"]["files"])


def scores(x):
    global _session
    if not _lock.acquire(timeout=2):
        raise RuntimeError("Busy")
    try:
        if _session is None:
            if not all(matches(ROOT / "yamnet" / k, h) for k, h in MANIFEST["yamnet"]["files"].items()):
                raise RuntimeError("Install the optional classifier")
            import onnxruntime as ort

            ort.disable_telemetry_events()
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 2
            _session = ort.InferenceSession(
                str(ROOT / "yamnet" / "yamnet.onnx"), opts, providers=["CPUExecutionProvider"]
            )
        frames = _session.run(["output_0"], {_session.get_inputs()[0].name: x.astype(np.float32)})[0]
        return {label: round(float(frames[:, idx].max()), 5) for label, idx in LABELS.items()}
    finally:
        _lock.release()
