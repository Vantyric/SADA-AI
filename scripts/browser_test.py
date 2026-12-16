"""Chromium regression harness. Uses loopback and synthetic media only.

With axe-core installed in ../qa or AXE_PATH set, include WCAG scans.
Set SADA_BROWSER_REPORT=1 to save a complete run to the report directory.
"""

import json
import os
import socket
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from ai import awareness
from services.api import app, engine

ROOT = Path(__file__).resolve().parents[1]
AXE = Path(os.getenv("AXE_PATH", ROOT.parent / "qa/node_modules/axe-core/axe.min.js"))
DEMO = ROOT / "private/demo.wav"
SAVE = os.environ.get("SADA_BROWSER_REPORT") == "1"
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


def run(url):
    assert not SAVE or AXE.is_file(), "Set AXE_PATH for the full accessibility report."
    result = {
        "version": app.version,
        "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "checks": [],
        "axe": {},
        "axe_tags": TAGS,
        "overflow": [],
        "limits": [
            "Headless Chromium only, no hardware or participants.",
            "Playwright network isolation, not physical disconnection or native installation.",
            "Synthetic capture tests transport, not accuracy or intelligibility.",
            "Automated WCAG checks cannot establish conformance.",
        ],
    }

    def passed(label):
        result["checks"].append(label)
        print("PASS", label, flush=True)

    with sync_playwright() as p:
        args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
        if DEMO.is_file():
            args.append("--use-file-for-fake-audio-capture=" + str(DEMO))
        browser = p.chromium.launch(args=args)
        result["chromium"] = browser.version
        context = browser.new_context(viewport={"width": 1320, "height": 880}, reduced_motion="reduce")
        errors, outside = [], []
        page = context.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda err: errors.append(str(err)))

        def intercept(route):
            if route.request.url.startswith(url + "/"):
                route.continue_()
            else:
                outside.append(route.request.url)
                route.abort()

        context.route("**/*", intercept)
        page.goto(url)
        ui = page.locator
        expect(ui("#visualText")).to_be_visible()
        ui("#speech").click()
        expect(ui("#examples button").first).to_be_visible()
        deadline = time.monotonic() + 12
        while not page.evaluate("() => !!navigator.serviceWorker.controller"):
            assert time.monotonic() < deadline, "Service worker did not claim the page"
            page.wait_for_timeout(100)
        passed("service worker controls the page")
        if AXE.is_file():
            page.evaluate(AXE.read_text() + "\n;void 0;")
            result["axe_version"] = page.evaluate("window.axe.version")

        def scan(label):
            if not AXE.is_file():
                return
            output = page.evaluate(
                """async tags => {
              const r=await window.axe.run(document,{runOnly:{type:'tag',values:tags}})
              return {passed_rules:r.passes.length,manual_review:r.incomplete.map(v=>v.id),
                violations:r.violations.map(v=>({id:v.id,impact:v.impact,
                  targets:v.nodes.map(n=>n.target.join(' ')),detail:v.nodes[0].failureSummary}))}
            }""",
                TAGS,
            )
            result["axe"][label] = output
            print("AXE", label, output["violations"], flush=True)

        def nav(key):
            if ui("#menu").is_visible():
                ui("#menu").click()
            ui("#" + key).click()
            if key == "dashboard":
                expect(ui("#metrics table").first).to_be_visible()
            if key == "sound":
                expect(ui("#soundConsent")).to_be_visible()

        scan("speech-ar")
        for key in (
            "home",
            "quick",
            "dictionary",
            "access",
            "privacy",
            "diagnostics",
            "signs",
            "research",
            "dashboard",
            "sound",
            "chat",
        ):
            nav(key)
            scan(key + "-ar")
        nav("dashboard")
        expect(page.get_by_role("heading", name="الاستدلال المحلي في v0.5.0")).to_be_visible()
        expect(page.get_by_role("cell", name="Small / MPS", exact=True)).to_be_visible()
        passed("navigation and live report tables")
        nav("speech")
        if engine.ready and DEMO.is_file():
            ui("#sample").click()
            expect(ui("#add")).to_be_visible(timeout=90000)
            result["demo"] = {
                "transcript": ui("#phrase").input_value(),
                "meaning": ui("#result").inner_text(),
            }
            assert result["demo"]["transcript"] and result["demo"]["meaning"]
            ui("#speak").click()
            expect(ui("#confirmation")).to_be_visible()
            ui("#revise").click()
            ui("#add").click()
            expect(ui("#confirmAction")).to_be_visible()
            ui("#dismiss").click()
            passed("local synthetic ASR and explicit send/playback gates")
            ui("#upload").set_input_files(DEMO)
            expect(ui("#add")).to_be_visible(timeout=90000)
            passed("PCM WAV import")
            page.evaluate("""() => {
              const m=navigator.mediaDevices
              m.getUserMedia=async ()=>{throw new DOMException('Denied','NotAllowedError')}
            }""")
            ui("#record").click()
            expect(ui("#notice")).to_contain_text("الميكروفون")
            expect(ui("#record")).to_be_enabled()
            page.evaluate("() => {delete navigator.mediaDevices.getUserMedia}")
            passed("mock microphone denial and recovery")

        ui("#phrase").fill("ما أگدر أجي")
        ui("#phrase").press("Control+Enter")
        expect(ui("#result")).to_have_text("لا أستطيع الحضور.")
        ui("#add").click()
        ui("#reply").fill("باچر نتقابل")
        ui("#reply").press("Enter")
        expect(ui("#log")).to_contain_text("باچر نتقابل")
        ui(".editMessage").last.click()
        ui("#reply").fill("نلتقي باچر")
        ui("#send").click()
        expect(ui("#log")).to_contain_text("نلتقي باچر")
        ui(".expandMessage").last.click()
        ui("#flip").click()
        expect(ui("#flip")).to_have_attribute("aria-pressed", "true")
        page.keyboard.press("Escape")
        passed("negation, keyboard submission, correction and shared-screen rotation")
        for i in range(60):
            ui("#reply").fill("مرحباً " + "ا" * (i + 1))
            ui("#reply").press("Enter")
        expect(ui("#log article")).to_have_count(62)
        ui("#export").click()
        with page.expect_download() as file:
            ui("#confirmAction").click()
        download = file.value
        assert "نلتقي باچر" in download.path().read_text(encoding="utf-8-sig")
        download.delete()
        ui("#erase").click()
        expect(ui("#log article")).to_have_count(0)
        passed("62-message chat, consented local export and erase")
        for mode in ("family", "market", "university", "government", "hospital", "help"):
            nav("quick")
            ui("#mode").select_option(mode)
            expect(ui("#phrases button")).to_have_count(6)
            ui("#phrases button").first.click()
            assert ui("#reply").input_value()
            expect(ui("#log article")).to_have_count(0)
            ui("#send").click()
            if mode == "hospital":
                ui("#confirmAction").click()
            expect(ui("#log article")).to_have_count(1)
            ui("#erase").click()
        passed("six phrase modes, unsent drafts and hospital confirmation")
        nav("dictionary")
        ui("#query").fill("شلونك")
        expect(ui("#view")).to_contain_text("كيف حالك")
        nav("access")
        ui("#contrast").click()
        ui("#increase").click()
        ui("#theme").click()
        ui("#language").click()
        expect(ui("html")).to_have_attribute("lang", "en")
        nav("speech")
        scan("speech-en-dark-contrast-110")
        for width in [1320, 768, 390, 320]:
            page.set_viewport_size({"width": width, "height": 850})
            for key in ("speech", "quick", "chat", "dashboard", "sound", "diagnostics"):
                nav(key)
                if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                    result["overflow"].append([width, key])
        result["layout_cases"] = 24
        print("OVERFLOW", result["overflow"], flush=True)
        page.set_viewport_size({"width": 1320, "height": 880})
        nav("privacy")
        ui("#wipe").click()
        nav("chat")
        expect(ui("#log article")).to_have_count(0)
        passed("search, theme, English, session wipe")

        if engine.ready and DEMO.is_file():
            context.grant_permissions(["microphone"], origin=url)
            nav("speech")
            ui("#record").click()
            expect(ui("#record.live")).to_be_visible()
            page.wait_for_timeout(2400)
            with page.expect_response(lambda r: r.url.endswith("/api/transcribe"), timeout=90000) as r:
                ui("#record").click()
            result["synthetic_mic_status"] = r.value.status
            expect(ui("#record")).to_be_enabled(timeout=90000)
            assert r.value.status in (200, 422)
            passed("Chromium synthetic file microphone capture and stop")
            if awareness.ready():
                nav("sound")
                ui("#soundConsent").check()
                with page.expect_response(lambda r: r.url.endswith("/api/sound"), timeout=20000) as r:
                    ui("#startSound").click()
                assert r.value.ok
                ui("#stopSound").click()
                expect(ui("#soundConsent")).not_to_be_checked()
                passed("sound classifier via fake device, explicit consent and stop")

        result["cached_paths"] = page.evaluate("""async () => {
          const urls=[]
          for (const name of await caches.keys()) {
            for (const request of await (await caches.open(name)).keys())
              urls.push(new URL(request.url).pathname)
          }
          return urls.sort()
        }""")
        assert "/" in result["cached_paths"]
        assert not any(path.startswith("/api/") for path in result["cached_paths"])
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded")
        expect(ui("#localLabel")).to_have_text("دون خادم", timeout=12000)
        expect(ui("#visualText")).to_be_visible()
        nav("speech")
        expect(ui("#record")).to_be_disabled()
        ui("#offlineChat").click()
        ui("#reply").fill("رسالة دون خادم")
        ui("#reply").press("Enter")
        expect(ui("#log")).to_contain_text("رسالة دون خادم")
        nav("quick")
        ui("#phrases button").first.click()
        assert ui("#reply").input_value()
        assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
        page.reload(wait_until="domcontentloaded")
        nav("chat")
        expect(ui("#log article")).to_have_count(0)
        context.set_offline(False)
        nav("diagnostics")
        ui("#recheck").click()
        expect(ui("#checks")).to_contain_text(app.version)
        passed("offline reload, chat, quick phrases, privacy and reconnect")
        result["page_errors"] = errors
        result["external_requests"] = outside
        context.close()
        browser.close()

    result["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    if SAVE:
        file = ROOT / "reports/v2/browser.json"
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    assert not errors and not outside, (errors, outside)
    assert not result["overflow"], result["overflow"]
    assert not any(v["violations"] for v in result["axe"].values()), "axe violations"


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
