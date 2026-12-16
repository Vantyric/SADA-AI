"""Exercise the visual translator on loopback with generated geometry and audio."""

import os
import socket
import statistics
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from playwright.sync_api import expect, sync_playwright

from scripts.browser_test import AXE, TAGS
from scripts.visual_fixture import make_library, make_video
from services.api import app

ROOT = Path(__file__).resolve().parents[1]


def run(url, fixture_root):
    demo = ROOT / "private" / "demo.wav"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                f"--use-file-for-fake-audio-capture={demo}",
                "--mute-audio",
                "--enable-unsafe-swiftshader",
            ]
        )
        context = browser.new_context(viewport={"width": 1350, "height": 880}, reduced_motion="reduce")
        outside, errors, lookups = [], [], []

        def intercept(route):
            if route.request.url.startswith(url + "/"):
                route.continue_()
            else:
                outside.append(route.request.url)
                route.abort()

        context.route("**/*", intercept)
        page = context.new_page()
        page.set_default_timeout(9000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request", lambda r: lookups.append(r.url) if r.url.endswith("/sign/translate") else None
        )
        page.add_init_script("window.speechSynthesis.getVoices = () => []")
        page.goto(url)
        ui = page.locator
        expect(ui("#visualCoverage")).to_contain_text("0")
        expect(ui("#visualVideo")).to_be_hidden()
        if target := os.getenv("SADA_VISUAL_SCREENSHOT"):
            page.screenshot(path=target)

        def accessibility():
            if AXE.is_file():
                page.evaluate(AXE.read_text() + "\n;void 0;")
                violations = page.evaluate(
                    "async tags => (await window.axe.run({runOnly:{type:'tag',values:tags}})).violations.map(v=>v.id)",
                    TAGS,
                )
                assert not violations, violations

        accessibility()
        ui("#visualText").fill("ما أگدر أجي")
        ui("#visualTranslate").click()
        expect(ui("#visualStatus")).to_contain_text("المكتبة خالية")
        print("PASS empty reviewed library renders honest status", flush=True)

        fixture = fixture_root / "geometry.mp4"
        make_video(fixture)
        make_library(fixture_root / "vault", fixture)
        page.reload()
        expect(ui("#visualCoverage")).to_contain_text("1")
        ui("#visualText").fill("ما أگدر أجي")
        ui("#visualTranslate").click()
        expect(ui("#visualMeaning")).to_have_text("لا أستطيع الحضور")
        assert ui("#visualDownload").is_hidden()
        ui("#visualSpeed").select_option("1.5")
        ui("#visualPlay").click()
        page.wait_for_function("() => document.querySelector('#visualVideo').currentTime > .2")
        ui("#visualReplay").click()
        page.wait_for_function("() => !document.querySelector('#visualVideo').paused")
        assert ui("#visualVideo").evaluate("v => v.playbackRate") == 1.5
        ui("#visualPlayer summary").click()
        expect(ui("#visualOriginal")).to_have_text("ما أگدر أجي")
        ui("#visualText").fill("أستطيع الحضور")
        expect(ui("#visualVideo")).to_be_hidden()
        ui("#visualTranslate").click()
        expect(ui("#visualStatus")).to_contain_text("غير متوفرة")
        print(
            "PASS verified-record lookup, synthetic H.264 playback, replay, speed and unmatched polarity",
            flush=True,
        )

        count = len(lookups)
        ui("#visualMic").click()
        ui("#visualRecord").click()
        expect(ui("#visualStop")).to_be_visible()
        page.wait_for_function("() => document.querySelector('#visualTime').textContent.includes('00:01 /')")
        ui("#visualStop").click()
        expect(ui("#visualRecStatus")).to_contain_text("راجع التفريغ", timeout=90000)
        assert ui("#visualText").input_value() and len(lookups) == count
        ui("#visualText").fill("ما أگدر أجي")
        ui("#visualTranslate").click()
        expect(ui("#decisionTitle")).to_have_text("أكّد تفريغ الصوت")
        assert len(lookups) == count
        ui("#confirmAction").click()
        expect(ui("#visualMeaning")).to_have_text("لا أستطيع الحضور")
        assert len(lookups) == count + 1
        print(
            "PASS microphone capture, actual local ASR, editing and independent confirmation", flush=True
        )

        ui("#visualReply").fill("الساعة خمسة")
        ui("#visualSpeak").click()
        with page.expect_response("**/api/v3/tts") as spoken:
            ui("#confirmAction").click()
        assert spoken.value.ok and spoken.value.body().startswith(b"RIFF")
        print("PASS confirmed reply yields actual Arabic WAV", flush=True)

        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        accessibility()
        ui("#visualAvatar").click()
        expect(ui("#avatarView canvas")).to_be_visible()
        ui("#avatarReplay").click()
        expect(ui("#avatarPlay")).to_have_text("إيقاف مؤقت")
        frames = page.evaluate("""() => new Promise(resolve => {
          const result=[]; let prior=0;
          const sample=now=>{if(prior) result.push(now-prior);prior=now;
            if(result.length<35) requestAnimationFrame(sample);else resolve(result)};
          requestAnimationFrame(sample);
        })""")
        ui("#avatarPlay").click()
        ui("#avatarZoom").press("ArrowRight")
        print(
            f"PASS rendered WebGL rig at 390px, rAF median {statistics.median(frames):.1f} ms",
            flush=True,
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("""async () => (await caches.keys()).every(n=>n.startsWith('sada-static-'))
          && await caches.open('sada-static-6.0.0').then(c=>c.keys()).then(keys=>keys.every(r=>!r.url.includes('/api/')))""")
        assert not outside and not errors, (outside, errors)
        print("PASS viewport, accessibility, static-only PWA cache and no external requests", flush=True)
        browser.close()


if __name__ == "__main__":
    # Do not touch the operator or default vault.
    with TemporaryDirectory(prefix="sada-visual-") as directory, socket.socket() as sock:
        temp = Path(directory)
        os.environ["SADA_VISUAL_VAULT"] = str(temp / "vault")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(160):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            run(f"http://127.0.0.1:{sock.getsockname()[1]}", temp)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
