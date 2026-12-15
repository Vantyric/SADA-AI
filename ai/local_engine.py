"""Fixed local backends and conservative optional review."""

import importlib.util
import json
import os
import platform
import re
import threading
from time import perf_counter

from ai.dialect import analyze
from ai.integrity import verify
from ai.speech import Engine
from scripts.fetch import MANIFEST, ROOT, matches

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"


def verified(name):
    return all(matches(ROOT / name / f, value) for f, value in MANIFEST[name]["files"].items())


class MLXSpeech:
    """Bounded, quantized Turbo. Only a hash-checked directory can be opened."""

    def __init__(self, *, name="mlx-turbo-q4", gated=True):
        if name not in {"mlx-turbo-q4", "mlx-large-q4"}:
            raise ValueError("Invalid MLX speech model")
        self.gated = gated
        self.name = name
        self.precision = "int4"
        self.device = "mlx"
        self.profile = "mlx-q4"
        self.ready = importlib.util.find_spec("mlx_whisper") is not None and verified(self.name)
        self.failed = False
        self.model = None
        self.backup = None

    def load(self):
        if not self.ready:
            raise RuntimeError("MLX runtime or verified weights unavailable")
        if self.model is None:
            from mlx_whisper import transcribe

            self.model = transcribe
        return self

    def fallback(self):
        self.backup = Engine("small", "cpu")
        self.device = "cpu"
        self.profile = "legacy"
        self.precision = "int8"
        self.name = "small"
        self.model = None

    def transcribe(self, samples, *, hints=None):
        if self.backup:
            return self.backup.transcribe(samples, hints=hints)
        start = perf_counter()
        if self.gated:
            from faster_whisper.vad import VadOptions, get_speech_timestamps

            segments = get_speech_timestamps(
                samples, VadOptions(threshold=0.42, min_speech_duration_ms=120)
            )
            if not segments:
                return "", round((perf_counter() - start) * 1000, 2)
        self.load()
        out = self.model(
            samples,
            path_or_hf_repo=str(ROOT / self.name),
            language="ar",
            task="transcribe",
            temperature=0.0,
            condition_on_previous_text=False,
            word_timestamps=False,
            without_timestamps=True,
            verbose=None,
            sample_len=160,
        )
        return out["text"].strip(), round((perf_counter() - start) * 1000, 2)


def speech_backend():
    mlx = os.getenv("SADA_ASR_BACKEND")
    apple_silicon = platform.machine() == "arm64" and platform.system() == "Darwin"
    if mlx in {"mlx-turbo-q4", "mlx-large-q4"} and apple_silicon:
        model = MLXSpeech(name=mlx)
        if model.ready:
            return model
    name = os.getenv("SADA_MODEL", "small")
    if name not in {"base", "small", "medium", "turbo", "cpp"}:
        name = "small"
    auto = apple_silicon and name in {"small", "medium"}
    device = os.getenv("SADA_DEVICE", "mps" if auto else "cpu")
    engine = Engine(name, device)
    engine.profile = "balanced" if device == "mps" else "legacy"
    return engine


LOCAL_PROMPT = (
    "بسّط الكلام العراقي بعربية واضحة. احفظ النفي والأسماء والأرقام والمواعيد. "
    "اقرأ السياق للتفسير فقط. أخرج العبارة وحدها، وإذا تعذر الفهم أعد الأصل دون تخمين."
)


def local_messages(source, context=""):
    return [
        {"role": "system", "content": LOCAL_PROMPT},
        {
            "role": "user",
            "content": json.dumps({"text": source, "context": context}, ensure_ascii=False),
        },
    ]


class LocalText:
    model_id = "mlx-qwen15-q4"

    def __init__(self, enabled=False):
        self.enabled = enabled
        self._lock = threading.Lock()
        self._model = None

    @property
    def available(self):
        return bool(self._model) or (
            self.enabled and importlib.util.find_spec("mlx_lm") is not None and verified(self.model_id)
        )

    def _load(self):
        if not self.available:
            raise RuntimeError("Local text weights unavailable")
        if self._model is None:
            from mlx_lm import load

            self._model = load(str(ROOT / self.model_id))
        return self._model

    def propose(self, source, context=""):
        if not self._lock.acquire(timeout=1):
            raise RuntimeError("Local reviewer busy")
        try:
            from mlx_lm import generate
            from mlx_lm.sample_utils import make_sampler

            model, tokenizer = self._load()
            messages = local_messages(source, context)
            prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            result = generate(
                model,
                tokenizer,
                prompt=prompt,
                max_tokens=96,
                sampler=make_sampler(temp=0),
                verbose=False,
            ).strip()
            if not 1 <= len(result) <= 400 or re.search(r"[\u202a-\u202e\u2066-\u2069\r\n]", result):
                raise ValueError("Malformed proposal")
            return result
        finally:
            self._lock.release()

    def check(self, source, context, rule):
        """Never replace SADA's output with an unverified generative proposal."""
        if not self.enabled or rule.get("safe") or not self.available:
            return rule
        try:
            proposal = self.propose(source, context)
            integrity = verify(source, proposal, context)
        except (ImportError, RuntimeError, OSError, ValueError, KeyError):
            return {**rule, "local_review": "unavailable"}
        if not integrity["safe"]:
            return {**rule, "local_review": "held", "needs_confirmation": True}
        return {**rule, "simplified": proposal, "local_review": "verified", "needs_confirmation": True}


def interpret(reviewer, text, context=""):
    return reviewer.check(text, context, analyze(text, context))
