"""Read only recognized settings. API credentials remain server-side."""

import os
import stat
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
MODELS = {
    "openai_text": ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra"),
    "openai_asr": ("gpt-transcribe",),
    "openai_tts": ("gpt-realtime-2.1-mini",),
    "gemini_text": ("gemini-4-hydrogen",),
    "gemini_tts": ("gemini-3.8-flash-tts",),
}
ENV_MODELS = {k: f"SADA_{k.upper()}_MODEL" for k in MODELS} | {"gemini_text": "SADA_GEMINI_MODEL"}


@dataclass(frozen=True)
class Limits:
    daily: int = 100_000
    chat: int = 30_000
    daily_calls: int = 30
    chat_calls: int = 8


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    keys: dict[str, str] = field(default_factory=dict, repr=False)
    models: dict[str, str] = field(default_factory=lambda: {k: v[0] for k, v in MODELS.items()})
    limits: Limits = field(default_factory=Limits)
    issue: str = ""
    gemini_paid_project: bool = False


def _usd(value):
    amount = Decimal(value)
    if not amount.is_finite() or not 0 <= amount <= 100 or amount.as_tuple().exponent < -6:
        raise ValueError
    return int(amount * 1_000_000)


def load_settings(path=ROOT / ".env", environ=None):
    env = os.environ if environ is None else environ
    values = {}
    try:
        if path.is_symlink():
            return Settings(issue="unsafe_file_permissions")
        if path.exists():
            mode = path.stat().st_mode
            if not stat.S_ISREG(mode) or mode & 0o077:
                return Settings(issue="unsafe_file_permissions")
            values = dotenv_values(path, interpolate=False)

        def get(name, default=""):
            return (env.get(name, values.get(name, default)) or "").strip()

        enabled = get("SADA_CLOUD_ENABLED", "0")
        paid = get("SADA_GEMINI_PAID_PROJECT", "0")
        if enabled not in ("0", "1") or paid not in ("0", "1"):
            raise ValueError
        keys = {p: get(v) for p, v in {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}.items()}
        if any(len(k) > 512 or any(ord(c) < 33 or ord(c) > 126 for c in k) for k in keys.values()):
            raise ValueError
        models = {key: get(ENV_MODELS[key], choices[0]) for key, choices in MODELS.items()}
        if any(model not in MODELS[name] for name, model in models.items()):
            return Settings(issue="model_without_pricing")
        calls = [
            int(get(key, default))
            for key, default in [("SADA_DAILY_REQUESTS", "30"), ("SADA_CHAT_REQUESTS", "8")]
        ]
        if any(not 0 <= c <= 5000 for c in calls):
            raise ValueError
        limits = Limits(_usd(get("SADA_DAILY_USD", "0.10")), _usd(get("SADA_CHAT_USD", "0.03")), *calls)
        return Settings(enabled == "1", keys, models, limits, gemini_paid_project=paid == "1")
    except (OSError, ValueError, InvalidOperation, UnicodeError):
        return Settings(issue="invalid_settings")
