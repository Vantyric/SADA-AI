"""Check generated samples, weights and local runtime."""

import platform
import sys
from pathlib import Path

from ai.awareness import ready as sound_ready
from ai.speech import decode
from services.api import build_engine


def main():
    print(platform.platform(), sys.version.split()[0])
    try:
        runtime = build_engine()
        if not runtime.ready:
            raise RuntimeError("Model missing or damaged")
        if runtime.device == "mps":
            try:
                runtime.load()
            except RuntimeError:
                print("Metal unavailable, testing CPU fallback.")
                runtime.fallback()
        sample = decode(Path("private/demo.wav").read_bytes())
        text, elapsed = runtime.transcribe(sample)
        if not text:
            raise RuntimeError("Sample not recognized")
    except (RuntimeError, ValueError, OSError) as exc:
        print("Speech check failed. Run make setup and retry.", type(exc).__name__)
        return 1
    print(f"{runtime.name} {runtime.precision} {runtime.device}: {elapsed:.0f} ms, synthetic fixture")
    print("Optional sound files:", "present" if sound_ready() else "absent, run make sound-setup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
