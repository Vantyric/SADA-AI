"""Conservative, offline speech pre-processing for paired ablations."""

import numpy as np

FRAME = 512
HOP = 256
WINDOW = np.hanning(FRAME).astype(np.float32)


def reduce_noise(samples):
    """Estimate stationary noise from quiet frames and limit attenuation to 6 dB.

    Preserve length and skip silent, short, clean-looking or continuously loud input.
    This does not make a voice-activity or intelligibility claim.
    """
    if len(samples) < 4096:
        return samples
    padded = np.pad(samples, (HOP, HOP + (HOP - len(samples) % HOP) % HOP))
    frames = np.lib.stride_tricks.sliding_window_view(padded, FRAME)[::HOP]
    rms = np.sqrt(np.mean(frames**2, axis=1))
    quiet, active = np.percentile(rms, [20, 90])
    if quiet < 0.003 or active < quiet * 2.5:
        return samples
    selected = frames[(rms > quiet * 0.5) & (rms <= quiet)]
    if len(selected) < 4:
        return samples
    noise = np.median(np.abs(np.fft.rfft(selected * WINDOW)), axis=0)
    transformed = np.fft.rfft(frames * WINDOW)
    gain = np.maximum(0.50, 1 - 0.68 * noise / (np.abs(transformed) + 1e-8))
    restored = np.fft.irfft(transformed * gain, n=FRAME) * WINDOW
    out, norm = np.zeros(len(padded)), np.zeros(len(padded))
    for i, frame in enumerate(restored):
        offset = i * HOP
        out[offset : offset + FRAME] += frame
        norm[offset : offset + FRAME] += WINDOW**2
    total = out[HOP : HOP + len(samples)] / norm[HOP : HOP + len(samples)]
    return np.clip(total, -1, 1).astype(np.float32)
