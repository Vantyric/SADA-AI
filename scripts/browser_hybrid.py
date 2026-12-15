"""Exercise cloud consent and fallback in Chromium with a server-side mock."""

import json
import socket
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import uvicorn
from playwright.sync_api import expect, sync_playwright

from ai.hybrid.budget import Ledger
from ai.hybrid.config import Settings
from ai.hybrid.engine import Hybrid
from ai.hybrid.providers import Providers
from scripts.browser_test import AXE, TAGS
from services import api


def exercise(url, calls):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1320, "height": 880})
        page = ctx.new_page()
        errors = []
        outside = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def intercept(route):
            if route.request.url.startswith(url + "/"):
                route.continue_()
            else:
                outside.append(route.request.url)
                route.abort()

        ctx.route("**/*", intercept)
        page.goto(url)
        ui = page.locator
        ui("#engines").click()
        expect(ui("#engineStats")).to_contain_text("لم يُختبر الاتصال")
        expect(ui("#engineMode")).to_have_value("local")
        if AXE.is_file():
            page.evaluate(AXE.read_text() + "\n;void 0;")
            violations = page.evaluate(
                """async tags => (await window.axe.run(document,{
                runOnly:{type:'tag',values:tags}})).violations.map(x=>x.id)""",
                TAGS,
            )
            assert not violations, violations
        ui("#engineMode").select_option("openai")
        ui("#speech").click()
        expect(ui("#examples button").first).to_be_enabled()
        ui("#phrase").fill("ما أگدر أجي")
        ui("#translate").click()
        expect(ui("#cloudConsent")).to_be_visible()
        ui("#cloudStay").click()
        expect(ui("#result")).to_have_text("لا أستطيع الحضور.")
        assert not calls
        ui("#translate").click()
        expect(ui("#cloudConsent")).to_be_visible()
        ui("#cloudAllow").click()
        expect(ui("#cloudAlternatives")).to_contain_text("أستطيع الحضور.")
        expect(ui("#result")).to_have_text("لا أستطيع الحضور.")
        expect(ui("#warnings")).to_contain_text("النفي")
        ui("#add").click()
        expect(ui("#confirmAction")).to_be_visible()
        ui("#dismiss").click()
        assert len(calls) == 1
        ui("#translate").click()
        ui("#cloudAllow").click()
        expect(ui("#sourceEngine")).to_contain_text("تعذّر الاتصال بالمزود")
        expect(ui("#result")).to_have_text("لا أستطيع الحضور.")
        ui("#engines").click()
        expect(ui("#engineStats")).to_contain_text("آخر طلب تعثّر")
        expect(ui("#engineStats")).to_contain_text("2 / 8")
        assert len(calls) == 2
        assert all("api.openai.com" == c[0] and c[1] == "/v1/responses" for c in calls)
        assert not errors and not outside, (errors, outside)
        print("Hybrid Chromium: local default, one-time consent, conflict, fallback and usage passed.")
        ctx.close()
        browser.close()


def main():
    calls = []

    def upstream(request):
        calls.append((request.url.host, request.url.path))
        if len(calls) > 1:
            return httpx.Response(503)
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
                                "text": json.dumps({"text": "أستطيع الحضور.", "uncertain": False}),
                            }
                        ],
                    }
                ],
                "usage": {"input_tokens": 34, "output_tokens": 11},
            },
        )

    previous = api.hybrid
    with TemporaryDirectory(prefix="sada-mock-ledger-") as tmp, socket.socket() as sock:
        settings = Settings(enabled=True, keys={"openai": "browser-mock-only", "gemini": "mock-unused"})
        api.hybrid = Hybrid(
            settings,
            Providers(settings, httpx.MockTransport(upstream)),
            Ledger(Path(tmp) / "private" / "usage.db", settings.limits),
        )
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(api.app, access_log=False, proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            exercise(f"http://127.0.0.1:{sock.getsockname()[1]}", calls)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            api.hybrid = previous


if __name__ == "__main__":
    main()
