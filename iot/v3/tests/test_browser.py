"""Playwright acceptance against the real local pilot in isolated subprocesses."""

from contextlib import contextmanager
import csv
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
HEADINGS = {
    "overview": "Vehicle overview", "twin": "Digital twin", "battery": "Battery",
    "motor": "Motor", "inverter": "Inverter", "thermal": "Thermal",
    "charging": "Charging", "predictions": "Predictions", "assistant": "HealthCar AI assistant",
    "alerts": "Advisory history", "settings": "Vehicle settings",
    "sources": "Data sources", "research": "Original research",
}
UI_SYSTEMS = ("Battery", "Motor", "Inverter", "Thermal", "Charging")
GATEWAY_TOKEN = "test-gateway-token-for-isolated-browser-acceptance"


@contextmanager
def local_server(*args):
    with socket.socket() as reservation, tempfile.TemporaryDirectory() as root:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
        reservation.close()
        base = f"http://127.0.0.1:{port}"
        log = Path(root) / "server.log"
        isolated_db = ["--db", str(Path(root) / "gateway.sqlite3")] if "gateway" in args else []
        env = dict(os.environ, HEALTHCAR_PILOT_TOKEN=GATEWAY_TOKEN, HEALTHCAR_OPERATOR_TOKEN="",
                   TEMP=root, TMP=root, TMPDIR=root)
        with log.open("wb") as output:
            process = subprocess.Popen(
                [sys.executable, "-m", "iot.v3.launch", "--port", str(port), "--no-browser", *isolated_db, *args],
                cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT,
            )
            try:
                for _ in range(120):
                    if process.poll() is not None:
                        raise RuntimeError(log.read_text(encoding="utf-8"))
                    try:
                        with urlopen(f"{base}/api/state", timeout=1) as response:
                            state = json.load(response)
                        if state["gateway_only"] or (
                            len(state["assets"]) == 2 and all(asset["count"] >= 48 for asset in state["assets"])
                        ):
                            break
                    except URLError:
                        pass
                    time.sleep(.05)
                else:
                    raise RuntimeError("Local pilot failed to become ready")
                credential = re.search(r"token for Vehicle settings: (\S+)", log.read_text(encoding="utf-8"))
                yield base, credential.group(1) if credential else None
            finally:
                process.terminate()
                process.wait(timeout=10)


def research_fixture(root):
    work = root / "paderborn"
    work.mkdir()
    with sqlite3.connect(work / "iot.sqlite3") as db:
        db.execute("CREATE TABLE iot_measurements (payload TEXT)")
        db.execute("INSERT INTO iot_measurements VALUES ('{}')")
        db.execute("CREATE TABLE iot_inference (stream_id TEXT, sequence INTEGER, result_json TEXT, decision_json TEXT, computed_at TEXT)")
        db.execute("INSERT INTO iot_inference VALUES (?, ?, ?, ?, ?)", (
            "browser_fixture", 1, '{"decision":{"notification":true}}', '{"action":"early_warning"}', "fixture"
        ))
    (work / "complete.json").write_text("{}", encoding="utf-8")


class CockpitAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ.get("HEALTHCAR_CHROMIUM") or None,
            args=["--disable-gpu"],
        )
        cls.addClassCleanup(cls.browser.close)
        server = local_server()
        cls.base, cls.operator = server.__enter__()
        cls.addClassCleanup(server.__exit__, None, None, None)

    def page(self, base=None, width=1440, height=960):
        context = self.browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True)
        self.addCleanup(context.close)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(self.assertEqual, errors, [])
        page.goto(f"{base or self.base}/v3/")
        return page

    def go(self, page, slug):
        page.evaluate("(route) => { location.hash = route; }", slug)
        expect(page.get_by_role("heading", name=HEADINGS[slug], exact=True, level=1)).to_be_visible()

    def wait_for_source(self, page):
        expect(page.get_by_label("Active source")).to_have_value("bench/bench-healthcar")

    def check_width(self, page):
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url)

    def test_desktop_navigation_component_hotspots_and_legacy_routes(self):
        page = self.page()
        self.wait_for_source(page)
        expect(page.locator(".system-tile")).to_have_count(5)
        expect(page.locator(".summary-advisory").first).to_be_visible()
        page.get_by_role("link", name="Open digital twin").click()
        for system in UI_SYSTEMS:
            hotspot = page.get_by_role("button", name=f"{system} hotspot")
            hotspot.click()
            expect(hotspot).to_have_attribute("aria-pressed", "true")
            expect(page.locator("#twin-detail").get_by_role("heading", name=system, exact=True)).to_be_visible()
        page.get_by_role("link", name="Open charging monitoring").click()
        expect(page.locator("h1")).to_have_text("Charging")
        page.go_back()
        expect(page.locator("h1")).to_have_text("Digital twin")
        nav = page.get_by_role("navigation", name="Main navigation")
        for slug, heading in HEADINGS.items():
            nav.locator(f'a[href="#{slug}"]').click()
            expect(page.get_by_role("heading", name=heading, exact=True, level=1)).to_be_visible()
            expect(nav.locator(f'a[href="#{slug}"]')).to_have_attribute("aria-current", "page")
            self.check_width(page)
        for route, marker in [("/", 'id="overview"'), ("/service", 'id="settings-panel"')]:
            response = page.request.get(f"{self.base}{route}")
            self.assertTrue(response.ok)
            self.assertIn(marker, response.text())
        self.assertEqual(page.request.get(f"{self.base}/v3/unknown").status, 404)
        self.assertTrue(page.request.get(f"{self.base}/v3").url.endswith("/v3/"))

    def test_mobile_theme_keyboard_and_all_pages(self):
        page = self.page(width=390, height=844)
        self.wait_for_source(page)
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        expect(page.locator("body")).to_have_css("background-color", "rgb(255, 255, 255)")
        page.get_by_role("button", name="Switch to dark mode").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.get_by_role("button", name="Switch to light mode").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        for slug, heading in HEADINGS.items():
            menu = page.get_by_role("button", name="Open navigation")
            menu.click()
            nav = page.get_by_role("navigation", name="Main navigation")
            expect(nav.locator(f'a[href="#{slug}"]')).to_be_in_viewport()
            nav.locator(f'a[href="#{slug}"]').click()
            if slug == "overview":
                page.keyboard.press("Escape")
            expect(page.get_by_role("heading", name=heading, exact=True, level=1)).to_be_visible()
            expect(page.get_by_role("button", name="Open navigation")).to_have_attribute("aria-expanded", "false")
            self.check_width(page)
        page.set_viewport_size({"width": 320, "height": 720})
        self.go(page, "overview")
        self.check_width(page)

    def test_scenario_signal_history_filter_and_csv(self):
        page = self.page()
        self.wait_for_source(page)
        page.get_by_label("Active source").select_option("bench/bench-fast-charge")
        expect(page.locator("#mode")).to_contain_text("Synthetic telemetry")
        self.go(page, "charging")
        page.get_by_label("Signal", exact=True).select_option("charging_power_kw")
        expect(page.get_by_role("img", name="Charging power over time")).to_be_visible()
        page.get_by_label("Time window").select_option("30")
        page.locator("#sample-details summary").click()
        expect(page.locator(".sample-table")).to_be_visible()
        with page.expect_download() as result:
            page.get_by_role("button", name="Export CSV").click()
        with result.value.path().open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 11)
        self.assertEqual({row["mode"] for row in rows}, {"bench"})
        self.assertEqual({row["source_clock"] for row in rows}, {"utc_unix"})
        self.assertEqual({row["channel"] for row in rows}, {"charging_power_kw"})
        self.assertGreater(float(rows[-1]["value"]), 100)
        page.reload()
        expect(page.get_by_label("Active source")).to_have_value("bench/bench-fast-charge")
        self.go(page, "sources")
        expect(page.get_by_role("button", name="Selected")).to_be_disabled()
        page.get_by_role("button", name="Select source", exact=True).click()
        expect(page.locator("#connection-state")).to_contain_text("Road drive")

    def test_predictions_context_and_advisory_episode_filters(self):
        page = self.page()
        self.wait_for_source(page)
        self.go(page, "predictions")
        page.get_by_label("System").select_option("thermal")
        expect(page.locator("#predictions-data tbody tr")).to_have_count(1)
        expect(page.get_by_role("rowheader", name="Coolant temperature")).to_be_visible()
        expect(page.get_by_text("recent origins", exact=False)).to_be_visible()
        self.go(page, "assistant")
        page.get_by_role("button", name="Review thermal").click()
        expect(page.locator("#assistant-answer").get_by_text("Recent change", exact=False)).to_be_visible()
        expect(page.locator("#assistant-answer")).to_contain_text("configured range")
        self.go(page, "alerts")
        page.get_by_label("Status").select_option("resolved")
        expect(page.locator(".advisory-row")).to_have_count(1)
        page.locator(".advisory-row summary").click()
        expect(page.get_by_text("Opened", exact=True)).to_be_visible()
        page.get_by_label("System").select_option("charging")
        expect(page.get_by_text("No matching advisories")).to_be_visible()
        page.get_by_label("Status").select_option("open")
        page.get_by_label("System").select_option("thermal")
        expect(page.locator(".advisory-row")).to_have_count(1)

    def test_settings_validation_and_authenticated_readback(self):
        with local_server() as (base, token):
            page = self.page(base)
            self.wait_for_source(page)
            self.go(page, "settings")
            page.get_by_label("Measurement").select_option("battery_soc_pct")
            target = page.get_by_label("Minimum charge target (%)")
            expect(target).to_have_value("80")
            target.fill("71")
            page.get_by_label("Local operator token").fill("incorrect")
            page.get_by_role("button", name="Save advisory rule").click()
            expect(page.get_by_role("status").filter(has_text="Could not save")).to_contain_text("Unauthorized")
            page.get_by_label("Local operator token").fill(token)
            page.get_by_role("button", name="Save advisory rule").click()
            expect(page.get_by_role("status").filter(has_text="Rule saved")).to_be_visible()
            page.reload()
            page.get_by_label("Measurement").select_option("battery_soc_pct")
            expect(target).to_have_value("71")
            expect(page.get_by_label("Local operator token")).to_have_value("")

    def test_connection_controls_failures_and_recovery(self):
        page = self.page()
        self.wait_for_source(page)
        self.go(page, "sources")
        page.get_by_role("button", name="Pause updates").click()
        expect(page.locator("#connection-banner")).to_contain_text("Updates paused")
        def offline(request):
            request.fulfill(status=503, content_type="application/json", body='{"error":"Test outage"}')
        page.route("**/api/state", offline)
        page.get_by_role("button", name="Refresh connection").click()
        expect(page.locator("#connection-state")).to_contain_text("API unavailable")
        expect(page.locator("#connection-banner")).to_contain_text("Test outage")
        page.unroute("**/api/state", offline)
        page.get_by_role("button", name="Resume updates").click()
        expect(page.locator("#connection-state")).to_contain_text("Receiving samples")
        expect(page.locator("#connection-banner")).to_be_hidden()
        page.route("**/api/notifications", offline)
        self.go(page, "alerts")
        expect(page.get_by_text("Advisory history unavailable")).to_be_visible(timeout=8000)
        page.unroute("**/api/notifications", offline)
        expect(page.locator(".advisory-row").first).to_be_visible(timeout=8000)

    def test_gateway_empty_stale_fresh_and_ingress_isolation(self):
        with local_server("--mode", "gateway") as (base, _):
            page = self.page(base)
            expect(page.locator("#mode")).to_contain_text("Gateway only")
            expect(page.get_by_label("Active source")).to_be_disabled()
            self.go(page, "battery")
            expect(page.get_by_text("No telemetry received")).to_be_visible()
            self.go(page, "settings")
            expect(page.get_by_text("Settings unavailable", exact=True)).to_be_visible()
            headers = {"Authorization": f"Bearer {GATEWAY_TOKEN}"}
            packet = {"asset": "browser-fixture", "seq": 1, "timestamp": time.time() - 40,
                      "mode": "bench", "signals": {"battery_soc_pct": 58}}
            endpoint = f"{base}/api/telemetry"
            self.assertEqual(page.request.post(endpoint, headers=headers, data=packet).status, 400)
            packet["mode"] = "gateway"
            self.assertTrue(page.request.post(endpoint, headers=headers, data=packet).ok)
            self.go(page, "battery")
            expect(page.get_by_text("Last received value. The reading is stale.")).to_be_visible(timeout=8000)
            packet.update(seq=2, timestamp=time.time())
            self.assertTrue(page.request.post(endpoint, headers=headers, data=packet).ok)
            expect(page.locator("#signal-details")).to_contain_text("Receiving samples", timeout=8000)
            self.go(page, "motor")
            expect(page.get_by_text("No signal history")).to_be_visible()
            self.go(page, "sources")
            expect(page.get_by_text("Physical connectivity is unverified.", exact=False)).to_be_visible()
            expect(page.locator(".source-row")).to_have_count(1)

    def test_research_library_and_optional_read_only_runtime(self):
        page = self.page()
        self.go(page, "research")
        expect(page.locator(".study")).to_have_count(8)
        page.get_by_label("System").select_option("battery")
        expect(page.locator(".study")).to_have_count(2)
        page.get_by_text("NASA laboratory cells", exact=True).click()
        expect(page.get_by_text("0.4687 pp", exact=True)).to_be_visible()
        page.route("**/api/research", lambda request: request.fulfill(status=503))
        expect(page.get_by_text("Runtime API unavailable").first).to_be_visible(timeout=8000)
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            research_fixture(root)
            db = root / "paderborn" / "iot.sqlite3"
            before = db.read_bytes()
            with local_server("--mode", "gateway", "--research-dir", path) as (base, _):
                page = self.page(base)
                self.go(page, "research")
                page.get_by_label("System").select_option("motor")
                study = page.locator('.study[data-source="paderborn"]')
                expect(study.get_by_text("computed", exact=True)).to_be_visible()
                study.locator("summary").first.click()
                study.get_by_text("Inspect 1 recent model results").click()
                expect(study.locator("pre")).to_contain_text("browser_fixture")
                self.assertEqual(db.read_bytes(), before)

    def test_driver_historical_evidence_is_separate_and_read_only(self):
        page = self.page()
        page.goto(f"{self.base}/v3/drive/#demo")
        expect(page.locator("#research-status")).to_contain_text("No historical runtime configured")
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            research_fixture(root)
            db = root / "paderborn" / "iot.sqlite3"
            before = db.read_bytes()
            with local_server("--mode", "gateway", "--research-dir", path) as (base, _):
                page = self.page(base)
                page.goto(f"{base}/v3/drive/#demo")
                expect(page.locator("#research-status")).to_contain_text("separate assets")
                expect(page.locator("#research-results")).to_contain_text("Paderborn bearing condition")
                expect(page.locator("#research-results")).to_contain_text("Agent: early warning")
                expect(page.locator("#progress")).to_have_text("0 of 4 steps")
                page.route("**/api/research", lambda request: request.fulfill(status=503))
                page.get_by_role("button", name="Refresh results").click()
                expect(page.locator("#research-status")).to_contain_text("Historical runtime unavailable")
                expect(page.locator("#research-results li")).to_have_count(0)
                self.assertEqual(db.read_bytes(), before)

    def test_driver_service_navigation_and_recorded_replay(self):
        page = self.page(width=1440, height=900)
        page.get_by_role("link", name="Switch to Driver mode", exact=False).click()
        expect(page.get_by_role("heading", name="Your vehicle", exact=True)).to_be_visible()
        expect(page.locator("body")).to_have_css("background-color", "rgb(255, 255, 255)")
        expect(page.locator(".vehicle").first).to_have_css("background-color", "rgb(247, 247, 248)")
        expect(page.get_by_role("combobox", name="Data source", exact=True)).to_have_value("bench/bench-healthcar")
        expect(page.locator("#source-label")).to_have_text("Synthetic telemetry")
        page.get_by_role("combobox", name="Data source", exact=True).select_option("bench/bench-fast-charge")
        expect(page.get_by_role("combobox", name="Data source", exact=True)).to_have_value("bench/bench-fast-charge")
        self.check_width(page)
        page.get_by_role("link", name="Course demo", exact=True).click()
        expect(page.locator("#progress")).to_have_text("0 of 4 steps")
        for name in ("Start replay", "Show agent decision", "Show delivery", "Show operator decision"):
            page.get_by_role("button", name=name, exact=True).click()
        expect(page.locator("#progress")).to_have_text("4 of 4 steps")
        expect(page.locator("#approval-note")).to_be_visible()
        expect(page.locator("#records li")).to_have_count(4)
        page.set_viewport_size({"width": 390, "height": 844})
        self.check_width(page)
        page.get_by_role("link", name="Driver mode", exact=True).click()
        expect(page.locator("#driver-title")).to_be_visible()
        self.check_width(page)
        page.get_by_role("link", name="Service mode", exact=False).first.click()
        expect(page.get_by_role("heading", name="Vehicle overview", exact=True)).to_be_visible()

    @unittest.skipUnless(os.environ.get("HEALTHCAR_SCREENSHOTS"), "Screenshot output directory not requested")
    def test_capture_presentation_screenshots(self):
        folder = Path(os.environ["HEALTHCAR_SCREENSHOTS"])
        folder.mkdir(exist_ok=True, parents=True)
        page = self.page()
        self.wait_for_source(page)
        expect(page.locator(".summary-advisory").first).to_be_visible()
        page.screenshot(path=folder / "HealthCar-Overview-Light.png", full_page=True, animations="disabled")
        page.get_by_role("button", name="Switch to dark mode").click()
        page.screenshot(path=folder / "HealthCar-Overview-Dark.png", full_page=True, animations="disabled")
        self.go(page, "twin")
        page.get_by_role("button", name="Battery hotspot").click()
        page.get_by_role("button", name="Switch to light mode").click()
        page.screenshot(path=folder / "HealthCar-Digital-Twin-Light.png", full_page=True, animations="disabled")
        self.go(page, "thermal")
        expect(page.get_by_role("img", name="Coolant temperature over time")).to_be_visible()
        page.screenshot(path=folder / "HealthCar-Thermal-Monitoring-Light.png", full_page=True, animations="disabled")
        self.go(page, "research")
        page.get_by_label("System").select_option("thermal")
        page.get_by_text("CUPRA Born thermal grid", exact=True).click()
        expect(page.get_by_text("0.602 °C", exact=True)).to_be_visible()
        page.screenshot(path=folder / "HealthCar-Research-Evidence-Light.png", full_page=True, animations="disabled")
        mobile = self.page(width=390, height=844)
        self.wait_for_source(mobile)
        expect(mobile.locator(".summary-advisory").first).to_be_visible()
        mobile.screenshot(path=folder / "HealthCar-Overview-Mobile.png", full_page=True, animations="disabled")

        page.goto(f"{self.base}/v3/drive/")
        expect(page.get_by_role("combobox", name="Data source", exact=True)).to_have_value("bench/bench-healthcar")
        page.screenshot(path=folder / "HealthCar-Driver-Desktop.png", full_page=True, animations="disabled")
        page.get_by_role("link", name="Course demo", exact=True).click()
        for name in ("Start replay", "Show agent decision", "Show delivery", "Show operator decision"):
            page.get_by_role("button", name=name, exact=True).click()
        page.screenshot(path=folder / "HealthCar-Course-Demo.png", full_page=True, animations="disabled")
        mobile.goto(f"{self.base}/v3/drive/")
        expect(mobile.get_by_role("combobox", name="Data source", exact=True)).to_have_value("bench/bench-healthcar")
        mobile.screenshot(path=folder / "HealthCar-Driver-Mobile.png", full_page=True, animations="disabled")
