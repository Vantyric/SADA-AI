"""Test approved-flow UI wiring with mock transports. Does not read API keys."""

import base64
import json
import socket
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from ai.dialect import analyze
from ai.hybrid.budget import Ledger
from ai.hybrid.config import Limits, Settings
from ai.hybrid.engine import Hybrid
from ai.hybrid.providers import Providers, audio_wav
from scripts.validation_plan import ASR_REFERENCE, TEXT_SOURCE, TTS_SOURCE, fixture
from services import api


def _approve(page, provider):
    modal = page.locator("#cloudConsent")
    expect(modal).to_be_visible()
    if provider == "gemini":
        expect(modal.locator("#cloudAllow")).to_be_disabled()
        modal.locator("#geminiNonpersonal").check()
    modal.locator("#cloudAllow").click()


def _exercise(ctx, url, provider, audio):
    page = ctx.new_page()
    page.add_init_script("""
    (() => {
        const NativeAudio = window.Audio;
        window.sadaAudioPlayed = false;
        window.Audio = class extends NativeAudio {
            constructor(source) {
                super(source);
                this.addEventListener('playing', () => { window.sadaAudioPlayed = true });
            }
        };
    })();
    """)
    faults = []
    page.on("pageerror", lambda error: faults.append(str(error)))
    page.goto(url, wait_until="domcontentloaded")
    ui = page.locator
    ui("#engines").click()
    expect(ui("#engineStats")).to_contain_text("لم يُختبر الاتصال")
    ui("#engineMode").select_option(provider)
    ui("#speech").click()
    with page.expect_response(lambda r: r.url.endswith("/api/transcribe")) as recorded:
        ui("#upload").set_input_files(
            {
                "name": "synthetic-v4.wav",
                "mimeType": "audio/wav",
                "buffer": audio,
            }
        )
        _approve(page, provider)
    data = recorded.value.json()
    assert recorded.value.status == 200 and data["routing"]["selected"] == provider
    expect(ui("#phrase")).to_have_value(ASR_REFERENCE)
    expect(ui("#add")).to_be_visible()
    ui("#add").click()
    ui("#confirmAction").click()
    expect(ui("#log")).to_contain_text("الحضور")
    ui("#speech").click()
    ui("#phrase").fill(TEXT_SOURCE)
    with page.expect_response(lambda r: r.url.endswith("/api/analyze")) as translated:
        ui("#translate").click()
        _approve(page, provider)
    assert translated.value.json()["routing"]["selected"] == provider
    expect(ui("#result")).to_have_text(analyze(TEXT_SOURCE)["simplified"])
    ui("#chat").click()
    ui("#reply").fill(TTS_SOURCE)
    ui("#send").click()
    if ui("#confirmAction").is_visible():
        ui("#confirmAction").click()
    expect(ui("#log")).to_contain_text(TTS_SOURCE)
    with page.expect_response(lambda r: r.url.endswith("/api/v3/tts")) as spoken:
        ui(".volumeMessage").last.click()
        _approve(page, provider)
    assert spoken.value.status == 200 and spoken.value.headers["x-sada-provider"] == provider
    deadline = time.monotonic() + 8
    while not page.evaluate("() => window.sadaAudioPlayed"):
        assert time.monotonic() < deadline, "Browser did not play mock WAV payload"
        page.wait_for_timeout(50)
    assert not faults, faults
    print(f"PASS {provider} mock ASR -> confirmed chat, text -> verified meaning, TTS -> playback")


def main():
    audio = fixture()
    pcm = b"\x00\x01" * 12_000
    voice_wav = audio_wav(pcm)
    observed = []
    outside = []

    def google(*parts):
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "steps": [{"type": "model_output", "content": list(parts)}],
                "usage": {
                    "total_input_tokens": 100,
                    "total_output_tokens": 45,
                    "total_thought_tokens": 2,
                },
            },
        )

    def upstream(req):
        if req.url.host == "api.openai.com":
            assert "authorization" in req.headers and "x-goog-api-key" not in req.headers
            if req.url.path.endswith("/audio/transcriptions"):
                assert audio in req.content
                observed.append(("openai", "asr"))
                return httpx.Response(200, json={"text": ASR_REFERENCE})
            assert req.url.path == "/v1/responses"
            assert json.loads(json.loads(req.content)["input"])["text"] == TEXT_SOURCE
            observed.append(("openai", "text"))
            value = json.dumps({"text": analyze(TEXT_SOURCE)["simplified"], "uncertain": False})
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [{"type": "message", "content": [{"type": "output_text", "text": value}]}],
                },
            )
        assert req.url.host == "generativelanguage.googleapis.com"
        assert req.url.path == "/v1beta/interactions"
        assert "x-goog-api-key" in req.headers and "authorization" not in req.headers
        payload = json.loads(req.content)
        if payload.get("response_format", {}).get("type") == "audio":
            assert payload["input"][0]["text"] == TTS_SOURCE
            observed.append(("gemini", "tts"))
            return google(
                {"type": "audio", "data": base64.b64encode(voice_wav).decode(), "mime_type": "audio/wav"}
            )
        if isinstance(payload["input"], list):
            assert base64.b64decode(payload["input"][1]["data"]) == audio
            observed.append(("gemini", "asr"))
            return google({"type": "text", "text": ASR_REFERENCE})
        assert json.loads(payload["input"])["text"] == TEXT_SOURCE
        observed.append(("gemini", "text"))
        return google(
            {
                "type": "text",
                "text": json.dumps({"text": analyze(TEXT_SOURCE)["simplified"], "uncertain": False}),
            }
        )

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def send(self, payload):
            data = json.loads(payload)
            assert data["response"]["input"][0]["content"][0]["text"] == TTS_SOURCE
            observed.append(("openai", "tts"))

        async def __aiter__(self):
            for event in (
                {"type": "response.output_audio.delta", "delta": base64.b64encode(pcm).decode()},
                {"type": "response.output_audio_transcript.done", "transcript": TTS_SOURCE},
                {"type": "response.done", "response": {"status": "completed"}},
            ):
                yield json.dumps(event)

    def mock_socket(url, **kwargs):
        assert url.startswith("wss://api.openai.com/v1/realtime")
        return Socket()

    original = api.hybrid
    settings = Settings(
        enabled=True,
        keys={"openai": "local-mock", "gemini": "local-mock"},
        limits=Limits(daily=100_000, chat=30_000, daily_calls=6, chat_calls=3),
    )
    with TemporaryDirectory(prefix="sada-synthetic-v4-") as folder, socket.socket() as sock:
        ledger = Ledger(Path(folder) / "private" / "usage.db", settings.limits)
        api.hybrid = Hybrid(
            settings, Providers(settings, httpx.MockTransport(upstream), mock_socket), ledger
        )
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(api.app, access_log=False, proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(args=["--mute-audio"])
                for provider in ("openai", "gemini"):
                    ctx = browser.new_context(viewport={"width": 1320, "height": 880})

                    def route(req):
                        if req.request.url.startswith(url + "/"):
                            req.continue_()
                        else:
                            outside.append(req.request.url)
                            req.abort()

                    ctx.route("**/*", route)
                    _exercise(ctx, url, provider, audio)
                    ctx.close()
                browser.close()
            assert not outside
            assert observed == [(p, t) for p in ("openai", "gemini") for t in ("asr", "text", "tts")]
            assert ledger.totals("")["day"][0] == 6
            print("PASS six mock-dispatched operations. Live inference requests: 0.")
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            api.hybrid = original


if __name__ == "__main__":
    main()
