import asyncio
import base64
import concurrent.futures
import json
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from ai.dialect import analyze
from ai.hybrid.budget import BudgetDenied, Ledger
from ai.hybrid.config import Limits, Settings, load_settings
from ai.hybrid.engine import Hybrid, Policy
from ai.hybrid.providers import Providers, audio_wav
from ai.hybrid.signals import materially_different
from benchmarks.hybrid import evaluate, plan, read_comparison
from benchmarks.synthesis import wav
from services import api

SESSION = "e" * 32
AUDIO = wav(np.sin(np.arange(16000) * 0.1))
VOICE = audio_wav(b"\x00\x01" * 2400)
STUB = {"openai": "unit-open-credential", "gemini": "unit-gem-credential"}


def make_settings(**overrides):
    return Settings(
        **(
            {
                "enabled": True,
                "gemini_paid_project": True,
                "keys": STUB,
                "limits": Limits(1_000_000, 1_000_000, 40, 20),
            }
            | overrides
        )
    )


def router(tmp_path, handler, **settings):
    config = make_settings(**settings)
    return Hybrid(
        config,
        Providers(config, httpx.MockTransport(handler)),
        Ledger(tmp_path / "private" / "usage.db", config.limits),
    )


def headers(mode="local", consent="", compare=False):
    return {
        "X-Sada": "1",
        "X-Sada-Mode": mode,
        "X-Sada-Session": SESSION,
        "X-Sada-Cloud": consent,
        "X-Sada-Compare": "1" if compare else "0",
    }


def openai_text(text, uncertain=False):
    return httpx.Response(
        200,
        json={
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(
                                {"text": text, "uncertain": uncertain}, ensure_ascii=False
                            ),
                        }
                    ],
                }
            ],
            "usage": {"input_tokens": 30, "output_tokens": 10},
        },
    )


def gemini(kind, **fields):
    return httpx.Response(
        200,
        json={
            "status": "completed",
            "steps": [
                {
                    "type": "model_output",
                    "content": [{"type": kind, **fields}],
                }
            ],
            "usage": {"total_input_tokens": 40, "total_output_tokens": 10, "total_thought_tokens": 11},
        },
    )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "window", type(api.window)())
    with TestClient(api.app, base_url="http://127.0.0.1:8765") as c:
        yield c


def test_env_permission_and_private_representation(tmp_path):
    path = tmp_path / ".env"
    path.write_text("OPENAI_API_KEY=unit-open-credential\nGEMINI_API_KEY=\nSADA_DAILY_USD=0.001234\n")
    path.chmod(0o644)
    assert load_settings(path, {}).issue == "unsafe_file_permissions"
    path.chmod(0o600)
    parsed = load_settings(path, {})
    assert parsed.keys["openai"] == STUB["openai"] and not parsed.enabled and parsed.limits.daily == 1234
    assert STUB["openai"] not in repr(parsed)
    assert load_settings(path, {"SADA_OPENAI_TEXT_MODEL": "unknown"}).issue == "model_without_pricing"
    assert load_settings(path, {"SADA_DAILY_USD": "NaN"}).issue == "invalid_settings"


@pytest.mark.parametrize(
    ("mode", "allowed", "enabled"),
    [
        ("local", "openai", True),
        ("openai", "", True),
        ("openai", "gemini", True),
        ("gemini", "gemini", False),
        ("hybrid", "openai,gemini", False),
    ],
)
def test_no_implicit_cloud(client, monkeypatch, tmp_path, mode, allowed, enabled):
    mocked = router(tmp_path, lambda r: pytest.fail("Unexpected external request"), enabled=enabled)
    monkeypatch.setattr(api, "hybrid", mocked)
    result = client.post("/api/analyze", json={"text": "ما أگدر أجي"}, headers=headers(mode, allowed))
    assert result.json()["simplified"] == "لا أستطيع الحضور."
    assert result.json()["routing"]["selected"] == "local"
    assert not mocked.ledger.path.exists()
    voice = client.post("/api/v3/tts", json={"text": "مرحبا"}, headers=headers(mode, allowed))
    if enabled:
        assert voice.status_code == 503
    else:
        assert voice.status_code == 200 and voice.headers["X-Sada-Provider"] == "espeak-ng-ar"


def test_openai_text_preserves_source_and_accounting(client, monkeypatch, tmp_path):
    def upstream(req):
        assert str(req.url) == "https://api.openai.com/v1/responses"
        assert req.headers["authorization"] == "Bearer " + STUB["openai"]
        assert "x-goog-api-key" not in req.headers
        data = json.loads(req.content)
        assert not data["store"] and data["model"] == "gpt-6-luna"
        assert data["text"]["format"]["strict"]
        assert "ما أگدر" in data["input"]
        return openai_text("أستطيع الحضور.")

    mocked = router(tmp_path, upstream)
    monkeypatch.setattr(api, "hybrid", mocked)
    payload = {"text": "ما أگدر أجي"}
    out = client.post("/api/analyze", headers=headers("openai", "openai"), json=payload).json()
    assert out["original"] == payload["text"]
    assert out["simplified"] == "لا أستطيع الحضور."
    assert not out["safe"] and out["needs_confirmation"] and "negation" in out["flags"]
    assert out["alternatives"][0]["text"] == "أستطيع الحضور."
    status = client.get("/api/v3/engines", headers=headers()).json()
    assert status["usage"]["session"]["calls"] == 1
    assert status["usage"]["session"]["estimated_micro_usd"] == 8
    assert status["providers"]["openai"]["last"]["outcome"] == "ok"
    assert all(secret not in json.dumps(status) for secret in STUB.values())
    assert mocked.ledger.path.stat().st_mode & 0o777 == 0o600
    raw = mocked.ledger.path.read_bytes()
    assert b"credential" not in raw and "أستطيع".encode() not in raw


def test_hybrid_keeps_supported_local_and_compares_ambiguity(client, monkeypatch, tmp_path):
    called = []

    def upstream(req):
        called.append(req.url.host)
        if req.url.host == "api.openai.com":
            return openai_text("الحساب ٢٠ ألفاً", True)
        data = json.loads(req.content)
        assert not data["store"] and data["cache_control"]["mode"] == "off"
        assert "authorization" not in req.headers and req.headers["x-goog-api-key"] == STUB["gemini"]
        return gemini("text", text=json.dumps({"text": "الحساب ١٠ آلاف", "uncertain": False}))

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream))
    settings = headers("hybrid", "openai,gemini", True)
    known = client.post("/api/analyze", json={"text": "شلونك"}, headers=settings).json()
    assert known["routing"]["selected"] == "local" and not called
    out = client.post("/api/analyze", json={"text": "هذوله ليش شايلين الچنطة"}, headers=settings).json()
    assert called == ["api.openai.com", "generativelanguage.googleapis.com"]
    assert out["original"] == out["simplified"] == "هذوله ليش شايلين الچنطة"
    assert "number" in out["flags"] and out["needs_confirmation"] and len(out["alternatives"]) == 2


@pytest.mark.parametrize("provider", ["openai", "gemini"])
def test_speech_adapters_same_audio(client, monkeypatch, tmp_path, provider):
    def upstream(req):
        if provider == "openai":
            assert str(req.url) == "https://api.openai.com/v1/audio/transcriptions"
            assert AUDIO in req.content and b"gpt-transcribe" in req.content
            return httpx.Response(200, json={"text": "ما أگدر أجي"})
        data = json.loads(req.content)
        assert data["model"] == "gemini-4-hydrogen"
        assert base64.b64decode(data["input"][1]["data"]) == AUDIO
        return gemini("text", text="ما أگدر أجي")

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream))
    out = client.post(
        "/api/transcribe",
        content=AUDIO,
        headers=headers(provider, provider) | {"Content-Type": "audio/wav"},
    ).json()
    assert out["routing"]["selected"] == provider
    assert out["needs_confirmation"] and out["simplified"] == "لا أستطيع الحضور."


@pytest.mark.parametrize("status", [401, 403, 404, 429, 503])
def test_http_fallback_uses_whisper(client, monkeypatch, tmp_path, status):
    monkeypatch.setattr(api.engine, "transcribe", lambda _, **kw: ("شلونك", 3))
    calls = []

    def upstream(req):
        calls.append(req.url.host)
        return httpx.Response(status, content=STUB["openai"])

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream))
    result = client.post(
        "/api/transcribe",
        content=AUDIO,
        headers=headers("openai", "openai,gemini") | {"Content-Type": "audio/wav"},
    )
    assert result.status_code == 200
    assert result.json()["original"] == "شلونك" and result.json()["routing"]["reason"] == "fallback"
    assert len(calls) == 1 and STUB["openai"] not in result.text


def test_timeout_and_invalid_response(client, monkeypatch, tmp_path):
    def upstream(req):
        if req.url.host == "api.openai.com":
            raise httpx.ReadTimeout("stub error containing an authorization header")
        return gemini("text", text="{broken")

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream))
    for provider, code in [("openai", "timeout"), ("gemini", "bad_response")]:
        out = client.post(
            "/api/analyze", headers=headers(provider, provider), json={"text": "اكتب لي"}
        ).json()
        assert out["routing"]["attempts"][0]["status"] == code


def test_no_cloud_when_budget_denied(client, monkeypatch, tmp_path):
    target = router(tmp_path, lambda r: pytest.fail("budget bypass"), limits=Limits(daily=0))
    monkeypatch.setattr(api, "hybrid", target)
    out = client.post("/api/analyze", headers=headers("openai", "openai"), json={"text": "شلونك"}).json()
    assert out["routing"]["attempts"][0]["status"] == "limit"


def test_concurrent_budget_and_restart(tmp_path):
    path = tmp_path / "vault" / "usage.db"
    ledger = Ledger(path, Limits(daily=20, chat=20, daily_calls=20, chat_calls=20))

    def reserve(_):
        try:
            return ledger.reserve(SESSION, "gemini", "asr", 10)
        except BudgetDenied:
            return None

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        ids = list(pool.map(reserve, range(8)))
    assert sum(i is not None for i in ids) == 2
    ledger.complete(next(i for i in ids if i), 12, "ok", 14)
    restarted = Ledger(path, ledger.limits)
    assert restarted.totals(SESSION)["day"] == (2, 22, 22)
    restarted.clock = lambda: __import__("datetime").datetime(2099, 1, 1)
    assert restarted.totals(SESSION)["day"] == (0, 0, 0)


def test_gemini_tts_wav(client, monkeypatch, tmp_path):
    def upstream(req):
        data = json.loads(req.content)
        assert data["model"] == "gemini-3.8-flash-tts"
        assert data["input"][0]["text"] == "موعدي غداً"
        return gemini("audio", data=base64.b64encode(VOICE).decode(), mime_type="audio/wav")

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream))
    r = client.post("/api/v3/tts", headers=headers("gemini", "gemini"), json={"text": "موعدي غداً"})
    assert r.status_code == 200 and r.content == VOICE
    assert r.headers["x-sada-provider"] == "gemini" and r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("transcript", ["موعدي غداً", "موعدي اليوم"])
def test_openai_tts_realtime(transcript):
    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def send(self, message):
            data = json.loads(message)
            assert data["type"] == "response.create" and data["response"]["conversation"] == "none"
            assert data["response"]["input"][0]["content"][0]["text"] == "موعدي غداً"

        async def __aiter__(self):
            for event in [
                {"type": "response.output_audio.delta", "delta": base64.b64encode(VOICE[44:]).decode()},
                {"type": "response.output_audio_transcript.done", "transcript": transcript},
                {
                    "type": "response.done",
                    "response": {
                        "status": "completed",
                        "usage": {"input_tokens": 63, "output_tokens": 21},
                    },
                },
            ]:
                yield json.dumps(event)

    def connect(url, **kw):
        assert url == "wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini"
        assert kw["proxy"] is None and kw["logger"].disabled
        return Socket()

    adapter = Providers(make_settings(), socket_connect=connect)
    if transcript == "موعدي غداً":
        r = asyncio.run(adapter.call("openai", "tts", text="موعدي غداً"))
        assert r.value == VOICE and r.cost > 0
    else:
        from ai.hybrid.providers import ProviderError

        with pytest.raises(ProviderError, match="speech_changed"):
            asyncio.run(adapter.call("openai", "tts", text="موعدي غداً"))


def test_hybrid_without_comparison_avoids_second_charge(tmp_path):
    calls = []

    def upstream(req):
        calls.append(req.url.host)
        return httpx.Response(200, json={"text": "أستطيع الحضور"})

    target = router(tmp_path, upstream)

    async def local():
        return analyze("ما أگدر أجي باچر؟ هذوله وين!")

    output = asyncio.run(target.speech(AUDIO, 1, Policy("hybrid", SESSION, ("openai", "gemini")), local))
    assert len(calls) == 1 and output["routing"]["selected"] == "local"
    assert output["needs_confirmation"] and output["alternatives"]


def test_asr_comparison_is_conservative_with_two_agreeing_candidates(tmp_path):
    candidates = {"openai": "أستطيع الحضور", "gemini": "أستطيع الحضور"}

    def upstream(req):
        if req.url.host == "api.openai.com":
            return httpx.Response(200, json={"text": candidates["openai"]})
        return gemini("text", text=candidates["gemini"])

    target = router(tmp_path, upstream)

    async def local():
        return analyze("ما أگدر أجي باچر؟ هذوله وين!")

    output = asyncio.run(
        target.speech(AUDIO, 1, Policy("hybrid", SESSION, ("openai", "gemini"), True), local)
    )
    assert len(output["routing"]["attempts"]) == 2
    assert output["routing"]["selected"] == "local" and not output["safe"]
    assert "negation" in output["flags"] and output["needs_confirmation"]


def test_price_plan_and_paired_failures():
    quote = plan([5] * 36, {"openai": "gpt-transcribe", "gemini": "gemini-4-hydrogen"})
    assert quote["requests"] == 72 and quote["total_reserve_micro_usd"] == 215676
    result = evaluate(
        [
            {"ref": "ما أگدر أجي", "text": "", "ms": 20, "cost": 100},
            {"ref": "شكد الحساب", "text": "شكد الحساب", "ms": 10, "cost": 200},
        ],
        "openai",
    )
    assert (
        result["failure_rate"] == 0.5 and result["negation_total"] == 1 and not result["negation_match"]
    )
    assert result["cost_micro_usd"] == 300 and result["wer"] > 0
    assert read_comparison(Path("/absent-example-protected.json")) is None
    assert not materially_different("موعد ٢٠/١٢", "موعد 20/12")
    assert materially_different("موعد ٢/١٢", "موعد ٢/١٣")


def test_no_cross_origin_cloud(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "hybrid", router(tmp_path, lambda r: pytest.fail("network")))
    r = client.post(
        "/api/analyze",
        headers=headers("openai", "openai") | {"Origin": "https://other.invalid"},
        json={"text": "شلونك"},
    )
    assert r.status_code == 403


def test_gemini_unpaid_requires_nonpersonal_input(client, monkeypatch, tmp_path):
    calls = []

    def upstream(req):
        calls.append(req.url.host)
        return gemini("text", text=json.dumps({"text": "كيف حالك؟", "uncertain": False}))

    monkeypatch.setattr(api, "hybrid", router(tmp_path, upstream, gemini_paid_project=False))
    route = headers("gemini", "gemini")
    blocked = client.post("/api/analyze", headers=route, json={"text": "شلونك"}).json()
    assert blocked["routing"]["reason"] == "gemini_nonpersonal_required" and not calls
    ok = client.post(
        "/api/analyze", headers=route | {"X-Sada-Gemini-Nonpersonal": "1"}, json={"text": "شلونك"}
    ).json()
    assert ok["routing"]["selected"] == "gemini" and len(calls) == 1


def test_benchmarks_vault_requires_exact_per_provider_grant(tmp_path):
    import hashlib

    from benchmarks.hybrid import load_clips

    rows = []
    for index, split in enumerate(("train", "validation", "test"), 1):
        sample = str(index) * 32
        data = wav(np.sin(np.arange(16000) * index / 100))
        rows.append(
            dict.fromkeys(
                ["sample_id", "participant_id", "session_id", "source_id", "consent_id"], sample
            )
            | dict(
                sha256=hashlib.sha256(data).hexdigest(),
                permission="local_train" if index == 1 else "local_evaluate",
                consent="granted",
                expires="2099-12-31",
                split=split,
                region="central",
                modality="speech",
                review="transcript_checked",
                reviewer_id="e" * 32,
            )
        )
        (tmp_path / (sample + ".wav")).write_bytes(data)
    (tmp_path / "inventory.jsonl").write_text("\n".join(map(json.dumps, rows)))
    selected = rows[1]["sample_id"]
    (tmp_path / "references.json").write_text(json.dumps({selected: "ما أگدر أجي"}))
    permission = dict(
        purpose="cloud_speech_evaluation",
        expires="2099-12-31",
        consent_id=rows[1]["consent_id"],
        sha256=rows[1]["sha256"],
        providers=["openai"],
    )
    grant_file = tmp_path / "cloud-permissions.json"
    grant_file.write_text(json.dumps({selected: permission}))
    with pytest.raises(ValueError, match="provider-specific"):
        load_clips(tmp_path, "validation")
    permission["providers"].append("gemini")
    grant_file.write_text(json.dumps({selected: permission}))
    clips, speakers = load_clips(tmp_path, "validation")
    assert speakers == 1 and len(clips) == 1 and clips[0].seconds == 1
