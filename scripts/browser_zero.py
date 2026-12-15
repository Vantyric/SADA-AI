"""Actual local TTS playback and optional synthetic screenshot. No remote transport."""

import os
import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from services import api


def run(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--mute-audio"])
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        outside = []
        errors = []

        def route(request):
            if request.request.url.startswith(url + "/"):
                request.continue_()
            else:
                outside.append(request.request.url)
                request.abort()

        context.route("**/*", route)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""
          window.speechSynthesis.getVoices = () => [];
          window.sadaLocalPlayed = false;
          const OriginalAudio=window.Audio;
          window.Audio = class extends OriginalAudio {
            constructor(source) {
              super(source);
              this.addEventListener('playing',()=>{window.sadaLocalPlayed=true});
            }
          };
        """)
        page.goto(url)
        p = page.locator
        p("#engines").click()
        expect(p("#engineMode")).to_be_disabled()
        expect(p("#engineMode option")).to_have_count(1)
        expect(p("#engineStats")).to_contain_text("النطق العربي المحلي")
        p("#chat").click()
        p("#reply").fill("أهلاً وسهلاً")
        p("#send").click()
        expect(p("#log")).to_contain_text("أهلاً وسهلاً")
        with page.expect_response("**/api/v3/tts") as heard:
            p(".volumeMessage").last.click()
        assert heard.value.ok and heard.value.headers["x-sada-provider"] == "espeak-ng-ar"
        deadline = time.monotonic() + 8
        while not page.evaluate("() => window.sadaLocalPlayed"):
            assert time.monotonic() < deadline, "Local WAV was not played"
            page.wait_for_timeout(60)
        if target := os.getenv("SADA_SCREENSHOT"):
            p("#speech").click()
            p("#phrase").fill("ما أگدر أجي باچر")
            p("#translate").click()
            expect(p("#result")).to_have_text("لا أستطيع الحضور غداً.")
            page.screenshot(path=target)
        assert not outside and not errors, (outside, errors)
        print("PASS enforced local mode and actual Arabic WAV playback. No external browser requests.")
        context.close()
        browser.close()


if __name__ == "__main__":
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(api.app, access_log=False, proxy_headers=False)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            run(f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            thread.join(timeout=10)
