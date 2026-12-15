"""Isolated Arabic speech synthesis. The runtime downloads no voices."""

import importlib.util
import subprocess
import sys
import threading
from pathlib import Path

from ai.hybrid.providers import ProviderError, completed_audio

ROOT = Path(__file__).resolve().parents[1]
_slots = threading.BoundedSemaphore(1)
SOURCE = "espeak-ng-ar"


def ready():
    return importlib.util.find_spec("espeakng_loader") is not None


def speak(text):
    if not ready():
        raise ProviderError("local_voice_unavailable")
    if not _slots.acquire(timeout=1):
        raise ProviderError("local_voice_busy")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "ai.local_voice"],
            input=text.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=8,
            cwd=ROOT,
            # The worker does not inherit API credentials or network-related configuration.
            env={
                "PATH": "/usr/bin:/bin",
                "LC_ALL": "en_US.UTF-8",
                "HF_HUB_OFFLINE": "1",
                "ORT_DISABLE_TELEMETRY": "1",
            },
        )
        return completed_audio(result.stdout)
    except (OSError, ValueError, EOFError, subprocess.SubprocessError):
        raise ProviderError("local_voice_unavailable") from None
    finally:
        _slots.release()


def _worker():
    import av
    import numpy as np

    from ai.hybrid.providers import audio_wav
    from benchmarks.synthesis import synth

    text = sys.stdin.buffer.read(2048).decode("utf-8").strip()
    if not 1 <= len(text) <= 140:
        raise SystemExit(1)
    samples = np.clip(synth(text, speed=135) * 32768, -32768, 32767).astype("<i2")
    frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="s16", layout="mono")
    frame.sample_rate = 16_000
    resampler = av.AudioResampler(format="s16", layout="mono", rate=24_000)
    pcm = b"".join(
        f.to_ndarray().tobytes() for f in resampler.resample(frame) + resampler.resample(None)
    )
    sys.stdout.buffer.write(audio_wav(pcm))


if __name__ == "__main__":
    _worker()
