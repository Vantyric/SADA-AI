"""Candidate decoding policies. No phrase list or reference transcript prepended."""

import numpy as np

PROFILES = ("legacy", "greedy", "padded", "neutral", "turbo", "metal", "balanced")


def prepare(x, profile):
    if profile not in PROFILES:
        raise ValueError("Unknown profile")
    if profile == "padded":
        # Headroom for the onset of short utterances. Limit amplification.
        x = x - np.mean(x)
        x = x * min(2.0, 0.8 / max(0.01, float(np.abs(x).max())))
        if len(x) < 460000:
            x = np.pad(x, (3200, 6400))
    return x


def transcribe(model, x, profile):
    x = prepare(x, profile)
    args = dict(
        language="ar",
        task="transcribe",
        temperature=0.0,
        beam_size=1 if profile == "greedy" else 3,
        condition_on_previous_text=False,
        without_timestamps=True,
        max_new_tokens=160,
        no_repeat_ngram_size=4,
        vad_filter=True,
        vad_parameters={"threshold": 0.35, "min_silence_duration_ms": 700, "speech_pad_ms": 300},
    )
    if profile in ("neutral", "balanced"):
        args["initial_prompt"] = "حوار قصير باللهجة العراقية."
    segments, _ = model.transcribe(x, **args)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    if profile in ("neutral", "balanced") and "حوار قصير باللهجة العراقية" in text:
        return ""
    return text
