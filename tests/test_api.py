import socket

import numpy as np
import pytest
from fastapi.testclient import TestClient

from ai.speech import MAX_BYTES, AudioError, Engine, decode
from benchmarks.speech import distance, metrics
from benchmarks.synthesis import wav
from services import api


@pytest.fixture
def client():
    with TestClient(api.app, base_url="http://127.0.0.1:8765", headers={"X-Sada": "1"}) as c:
        yield c


def send(c, data):
    return c.post("/api/transcribe", content=data, headers={"Content-Type": "audio/wav"})


def test_contract(client):
    for path in (
        "/",
        "/app.js",
        "/style.css",
        "/capture.js",
        "/audio.js",
        "/mark.svg",
        "/icons.js",
        "/openapi.json",
    ):
        r = client.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert len(client.get("/api/examples").json()) >= 60
    r = client.post("/api/analyze", json={"text": "ما أگدر أجي"})
    assert r.json()["simplified"] == "لا أستطيع الحضور."
    assert r.json()["negated"]


@pytest.mark.parametrize("text", ["", "   ", "ع" * 401, None, 123])
def test_bad_text(client, text):
    assert client.post("/api/analyze", json={"text": text}).status_code == 422


def test_local(client):
    assert client.get("/api/health", headers={"Host": "example.org"}).status_code == 400
    assert (
        client.post(
            "/api/analyze", headers={"Origin": "http://localhost:4000"}, json={"text": "دير بالك"}
        ).status_code
        == 403
    )
    assert (
        client.post("/api/analyze", headers={"X-Sada": "0"}, json={"text": "دير بالك"}).status_code
        == 403
    )
    assert client.post("/api/analyze", content=b"example").status_code == 415
    assert client.post("/api/analyze", json={"text": "ف" * 2200}).status_code == 413
    assert send(client, b"0" * (MAX_BYTES + 1)).status_code == 413


@pytest.mark.parametrize("kind", ["empty", "truncated", "zero", "short", "constant", "rate", "long"])
def test_no_inference_on_invalid(client, kind):
    data = wav(np.ones(16000) * 0.05)
    payload = dict(
        empty=b"",
        truncated=data[:-120],
        zero=wav(np.zeros(16000)),
        short=wav(np.ones(200)),
        constant=data,
        rate=data[:24] + (8000).to_bytes(4, "little") + data[28:],
        long=wav(np.ones(480001)),
    )[kind]
    with pytest.raises(AudioError):
        decode(payload)
    assert send(client, payload).status_code == 422


def test_failure_recovery(client, monkeypatch):
    monkeypatch.setattr(api.engine, "failed", False)
    payload = wav(np.sin(np.arange(16000) * 0.1))

    def missing(_):
        raise RuntimeError("internal failure")

    monkeypatch.setattr(api.engine, "transcribe", missing)
    response = send(client, payload)
    assert response.status_code == 503 and "internal failure" not in response.text
    assert not api.slot.locked()
    assert client.post("/api/analyze", json={"text": "دير بالك"}).json()["status"] == "matched"


def test_metric():
    assert distance("x", "abc") == 3
    assert metrics([dict(ref="ما أجي", hyp="أجي", ms=1, same_rule=False)])["wer"] == 0.5


def test_bad_weights(tmp_path, monkeypatch):
    monkeypatch.setattr("ai.speech.ROOT", tmp_path)
    with pytest.raises(RuntimeError):
        Engine().load()


@pytest.mark.skipif(not api.engine.ready, reason="run make setup for the speech smoke test")
def test_synthetic_offline(client, monkeypatch):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append(1)
        raise RuntimeError("Python networking disabled")

    for method in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, method, blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    assert client.get("/api/health").json()["ready"]
    sample = client.get("/api/sample.wav")
    assert sample.status_code == 200
    r = send(client, sample.content)
    assert r.status_code == 200
    result = r.json()
    assert result["needs_confirmation"] and result["asr_ms"] > 0
    assert result["original"] and result["simplified"]
    if api.engine.name == "small":
        assert result["rule"] == "greeting.news"
    assert not attempts


@pytest.mark.parametrize(
    ("first", "alternative"),
    [
        ("ما أگدر أجي", "أگدر أجي"),
        ("دير ١١ بالك", "دير بالك"),
        ("شكراً لكم", "شكد حساب هاي؟"),
        ("شلونك يا عل", "شلونك يا علي؟"),
        ("دير بالك", "ديري بالج"),
        ("شلونك", "شلونك؟"),
    ],
)
def test_no_risky_suggestion(first, alternative):
    assert api.suggest(first, alternative) is None


def test_review_preserves_first_pass(client, monkeypatch):
    def simulated(_, hints=None):
        return ("شكو ماكو" if hints else "شاكو ماكوووو", 42)

    monkeypatch.setattr(api.engine, "name", "small")
    monkeypatch.setattr(api.engine, "transcribe", simulated)
    payload = wav(np.sin(np.arange(16000) * 0.1))
    assert send(client, payload).json()["suggestion"] is None
    client.headers["X-Sada-Review"] = "1"
    output = send(client, payload).json()
    assert output["original"] == output["simplified"] == "شاكو ماكوووو"
    assert output["suggestion"] == "شكو ماكو" and output["asr_ms"] == 84


@pytest.mark.skipif(
    not api.engine.ready or api.engine.name != "small", reason="offline small model required"
)
def test_real_second_pass(client):
    audio = client.get("/api/sample.wav?review=true")
    assert audio.status_code == 200
    client.headers["X-Sada-Review"] = "1"
    result = send(client, audio.content).json()
    assert result["needs_confirmation"]
    # Different CPU kernels may already resolve this on the first pass.
    if api.engine.profile == "balanced" and result["rule"] != "greeting.news":
        # A possible negation must not be overridden by a vocabulary hint.
        assert result["negated"] and result["suggestion"] is None
        assert result["status"] != "matched"
    elif result["rule"] != "greeting.news":
        assert result["suggestion"] and api.analyze(result["suggestion"])["rule"] == "greeting.news"
        assert result["original"] == result["simplified"]
