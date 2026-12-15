"""Browser checks for an isolated ephemeral server. No actual device permissions."""

import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from services.api import app, engine


def run(url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 880})
        errors = []
        outside = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        def intercept(route):
            if route.request.url.startswith(url + "/"):
                route.continue_()
            else:
                outside.append(route.request.url)
                route.abort()

        page.route("**/*", intercept)
        page.goto(url)
        ui = page.locator
        expect(ui("#examples button").first).to_be_visible()
        if engine.ready:
            ui("#sample").click()
            expect(ui("#result")).to_have_text("هل هناك أخبار جديدة؟", timeout=90000)
        ui("#phrase").fill("ما أگدر أجي")
        ui("#phrase").press("Control+Enter")
        expect(ui("#result")).to_have_text("لا أستطيع الحضور.")
        ui("#add").click()
        ui("#reply").fill("باچر نتقابل")
        ui("#reply").press("Enter")
        expect(ui("#log")).to_contain_text("باچر نتقابل")
        ui("#erase").click()
        expect(ui("#log")).not_to_contain_text("باچر نتقابل")
        ui("#dictionary").click()
        ui("#query").fill("شلونك")
        expect(ui("#view")).to_contain_text("كيف حالك")
        ui("#access").click()
        ui("#contrast").click()
        ui("#increase").click()
        ui("#theme").click()
        ui("#language").click()
        expect(ui("html")).to_have_attribute("lang", "en")
        ui("#speech").click()
        for width in [1320, 768, 390]:
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors and not outside, (errors, outside)
        browser.close()


if __name__ == "__main__":
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            run(f"http://127.0.0.1:{port}")
        finally:
            server.should_exit = True
            thread.join(timeout=10)
