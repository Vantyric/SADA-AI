"""Generate a synthetic fixture in a fresh process, never from user media."""

from pathlib import Path

from benchmarks.speech import DEMO, synth, wav

TARGET = Path(__file__).resolve().parents[1] / "private" / "demo.wav"

if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(wav(synth(DEMO)))
