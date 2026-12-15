import asyncio
import io
import wave
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from ai.acoustics import reduce_noise
from ai.hybrid.config import Settings
from ai.hybrid.errors import ProviderError
from ai.hybrid.providers import Providers
from ai.local_engine import LocalText
from ai.local_voice import speak
from benchmarks.synthesis import wav
from services import api


@pytest.mark.parametrize(
    ("provider", "task"),
    [
        ("openai", "asr"),
        ("openai", "text"),
        ("openai", "tts"),
        ("gemini", "asr"),
        ("gemini", "text"),
        ("gemini", "tts"),
    ],
)
def test_direct_provider_cannot_open_transport(provider, task, monkeypatch):
    config = Settings(enabled=True, keys={"openai": "fake-local", "gemini": "fake-local"})
    monkeypatch.setenv("SADA_CLOUD_ENABLED", "1")
    with patch("ai.hybrid.providers.httpx.AsyncClient", side_effect=AssertionError("Network opened")):
        with pytest.raises(ProviderError, match="zero_cost"):
            asyncio.run(
                Providers(config).call(provider, task, text="لا تتصل", audio=b"unused", seconds=0.5)
            )


def test_paid_headers_only_get_local_routes(monkeypatch, tmp_path):
    monkeypatch.setenv("SADA_CLOUD_ENABLED", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "untrusted-local-placeholder")
    monkeypatch.setenv("GEMINI_API_KEY", "untrusted-local-placeholder")
    monkeypatch.setattr(api.hybrid.ledger, "path", tmp_path / "new" / "usage.db")
    monkeypatch.setattr(api.engine, "transcribe", lambda _audio, **kwargs: ("ما أگدر أجي", 3))
    monkeypatch.setattr(api, "window", type(api.window)())
    headers = {
        "X-Sada": "1",
        "X-Sada-Mode": "hybrid",
        "X-Sada-Cloud": "openai,gemini",
        "X-Sada-Compare": "1",
        "X-Sada-Session": "d" * 32,
    }
    with TestClient(api.app, base_url="http://localhost", headers=headers) as client:
        state = client.get("/api/v3/engines").json()
        assert not state["enabled"] and state["zero_cost"] and state["local_voice"]
        text = client.post("/api/analyze", json={"text": "ما أگدر أجي"}).json()
        assert text["safe"] and text["routing"]["selected"] == "local"
        data = wav(0.05 * np.sin(np.arange(16000) * 0.1))
        audio = client.post(
            "/api/transcribe", content=data, headers={"Content-Type": "audio/wav"}
        ).json()
        assert audio["needs_confirmation"] and audio["routing"]["selected"] == "local"
        tts = client.post("/api/v3/tts", json={"text": "مرحبا"})
        assert tts.status_code == 200 and tts.headers["X-Sada-Provider"] == "espeak-ng-ar"
    assert not api.hybrid.ledger.path.exists()


def test_local_voice_real_pcm():
    data = speak("ما أستطيع الحضور الساعة الثامنة.")
    with wave.open(io.BytesIO(data)) as handle:
        assert handle.getframerate() == 24000 and handle.getnchannels() == 1
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
    assert len(pcm) > 12000 and np.max(np.abs(pcm.astype(int))) > 300
    assert len(data) < 1_500_000


def test_optional_model_cannot_replace_unknown_text(monkeypatch):
    reviewer = LocalText(enabled=True)
    monkeypatch.setattr(LocalText, "available", property(lambda self: True))
    monkeypatch.setattr(reviewer, "propose", lambda *_: "اذهب إلى البصرة الساعة خمسة.")
    source = "مو مفهوم شنو المطلوب"
    original = {"original": source, "simplified": source, "safe": False}
    checked = reviewer.check(source, "", original)
    assert checked["local_review"] == "held" and checked["simplified"] == source


def test_preprocess_preserves_duration_and_silence():
    rng = np.random.default_rng(717)
    source = rng.normal(0, 0.009, 16000).astype(np.float32)
    source[4000:11000] += np.sin(np.arange(7000) * 0.08) * 0.14
    output = reduce_noise(source)
    assert len(output) == len(source) and np.isfinite(output).all()
    assert np.std(output[500:3000]) < np.std(source[500:3000])
    assert np.array_equal(reduce_noise(np.zeros(16000)), np.zeros(16000))
