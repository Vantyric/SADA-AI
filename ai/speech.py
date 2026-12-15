"""Offline speech adapters. Never pass a Hub identifier to the inference runtime."""

import io
import os
import struct
import wave
from time import perf_counter

import numpy as np

from scripts.fetch import MANIFEST, ROOT, matches

os.environ["ORT_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

RATE = 16000
LIMIT = 30 * RATE
MAX_BYTES = LIMIT * 2 + 4096


class AudioError(ValueError):
    pass


def decode(body: bytes, *, allow_silence=False) -> np.ndarray:
    try:
        if (
            len(body) > MAX_BYTES
            or body[:4] != b"RIFF"
            or int.from_bytes(body[4:8], "little") != len(body) - 8
        ):
            raise AudioError("ملف WAV غير صالح.")
        with wave.open(io.BytesIO(body), "rb") as f:
            if (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getcomptype()) != (
                1,
                2,
                RATE,
                "NONE",
            ):
                raise AudioError("استخدم WAV أحادي القناة بترميز PCM16 وتردد 16 كيلوهرتز.")
            n = f.getnframes()
            if not RATE // 4 <= n <= LIMIT:
                raise AudioError("مدة الصوت بين ربع ثانية و٣٠ ثانية.")
            data = f.readframes(n)
            if len(data) != n * 2:
                raise AudioError("الصوت غير مكتمل.")
    except (wave.Error, EOFError, struct.error, RuntimeError, OverflowError) as exc:
        raise AudioError("تعذّر قراءة الملف الصوتي.") from exc
    x = np.frombuffer(data, dtype="<i2").astype("float32") / 32768
    if not allow_silence and (np.max(np.abs(x)) < 0.003 or np.std(x) < 0.0005):
        raise AudioError("الصوت خافت أو صامت. أعد المحاولة.")
    return x


class Engine:
    def __init__(self, name="small", device="cpu"):
        if (
            name not in {"base", "small", "medium", "turbo", "cpp"}
            or (device == "mps" and name not in {"small", "medium"})
            or device not in ("cpu", "mps")
        ):
            raise ValueError("Invalid speech runtime")
        self.name = name
        self.profile = "legacy"
        self.failed = False
        self.device = device
        self.path = ROOT / name
        self.model = None
        self.ready = all(matches(self.path / p, h) for p, h in MANIFEST[name]["files"].items())
        self.precision = "q5_1" if name == "cpp" else ("int8" if device == "cpu" else "float32")

    def fallback(self):
        self.device, self.profile, self.precision, self.model = "cpu", "legacy", "int8", None

    def load(self):
        if not self.ready:
            raise RuntimeError("Missing or invalid model")
        if self.model is None:
            if self.name == "cpp":
                from pywhispercpp.model import Model

                self.model = Model(
                    str(self.path / "ggml-small-q5_1.bin"),
                    n_threads=6,
                    language="ar",
                    print_progress=False,
                    print_realtime=False,
                    context_params={"use_gpu": False},
                )
            else:
                import onnxruntime

                onnxruntime.disable_telemetry_events()
                from faster_whisper import WhisperModel

                self.model = WhisperModel(
                    str(self.path),
                    device=self.device,
                    compute_type=self.precision,
                    cpu_threads=6,
                    local_files_only=True,
                )
        return self

    def transcribe(self, samples, *, hints=None):
        start = perf_counter()
        self.load()
        if self.profile == "balanced" and not hints:
            from ai.decoding import transcribe

            text = transcribe(self.model, samples, self.profile)
            return text, round((perf_counter() - start) * 1000, 2)
        if self.name == "cpp":
            segments = self.model.transcribe(
                samples, no_context=True, temperature=0.0, temperature_inc=0.0
            )
        else:
            segments, _ = self.model.transcribe(
                samples,
                language="ar",
                task="transcribe",
                beam_size=3,
                hotwords=hints,
                temperature=0.0,
                condition_on_previous_text=False,
                without_timestamps=True,
                max_new_tokens=160,
                no_repeat_ngram_size=4,
                vad_filter=True,
                vad_parameters=dict(threshold=0.35, min_silence_duration_ms=700, speech_pad_ms=300),
            )
        text = " ".join(s.text.strip() for s in segments).strip()
        return text, round((perf_counter() - start) * 1000, 2)
