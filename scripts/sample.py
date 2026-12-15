"""Generate a synthetic fixture in a fresh process, never from user media."""

from pathlib import Path

from benchmarks.speech import DEMO, SENTENCES, synth, wav

TARGET = Path(__file__).resolve().parents[1] / "private" / "demo.wav"

if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(wav(synth(DEMO)))

    # Replay the synthesis order of the clean, unvocalized second benchmark item.
    synth(SENTENCES[0])
    synth(SENTENCES[0], 190)
    TARGET.with_name("review.wav").write_bytes(wav(synth(SENTENCES[1])))
