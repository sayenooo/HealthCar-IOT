"""Record a real local browser demo; no fixture data or private archives are injected."""

from pathlib import Path
import time
import shutil

from playwright.sync_api import expect, sync_playwright
from test_browser import local_server


def main():
    out = Path("demo-video").resolve()
    out.mkdir(exist_ok=True)
    cues = []
    with local_server() as (base, _), sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--disable-gpu"])
        context = browser.new_context(
            viewport={"width": 1440, "height": 810},
            record_video_dir=str(out / "raw"),
            record_video_size={"width": 1440, "height": 810},
            reduced_motion="reduce",
        )
        page = context.new_page()
        video_path = Path(page.video.path())
        start = time.monotonic()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def hold(seconds, caption):
            begin = time.monotonic() - start
            page.wait_for_timeout(seconds * 1000)
            cues.append((begin, time.monotonic() - start, caption))

        def go(slug, title):
            page.locator(f'#navigation a[href="#{slug}"]').click()
            expect(page.get_by_role("heading", name=title, exact=True, level=1)).to_be_visible()

        try:
            page.goto(f"{base}/v3/drive/")
            expect(page.get_by_role("combobox", name="Data source", exact=True)).to_have_value("bench/bench-healthcar")
            expect(page.locator("#driver-status")).not_to_have_text("Checking the data source")
            expect(page.locator("#source-label")).to_have_text("Synthetic telemetry")
            hold(5, "HealthCar | Driver view · synthetic vehicle telemetry")
            page.get_by_role("link", name="Service mode", exact=False).first.click()
            expect(page.get_by_role("heading", name="Vehicle overview", exact=True)).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            expect(page.locator(".system-tile")).to_have_count(5)
            hold(5, "Five EV component domains in a single interface")
            page.get_by_role("link", name="Open digital twin").click()
            page.get_by_role("button", name="Thermal hotspot").click()
            hold(5, "Interactive digital twin | Explore the cooling system")
            go("thermal", "Thermal")
            expect(page.get_by_role("img", name="Coolant temperature over time")).to_be_visible()
            hold(5, "Incoming synthetic measurements and telemetry history")
            go("predictions", "Predictions")
            hold(4, "Experimental 30-second predictions | Evidence, not fault diagnosis")
            go("assistant", "HealthCar AI assistant")
            page.get_by_role("button", name="What stands out?", exact=True).click()
            hold(4, "Contextual agent | Recommendations from available evidence")
            page.locator(".driver-switch").click()
            page.get_by_role("link", name="Course demo", exact=True).click()
            page.get_by_role("button", name="Start replay", exact=True).click()
            hold(4, "Recorded Paderborn dataset | Historical sensor replica")
            page.get_by_role("button", name="Show agent decision", exact=True).click()
            hold(5, "Recorded course evidence | Autonomous warning decision")
            page.get_by_role("button", name="Show delivery", exact=True).click()
            hold(4, "Recorded MQTT delivery and acknowledgement")
            page.get_by_role("button", name="Show operator decision", exact=True).click()
            expect(page.locator("#approval-note")).to_be_visible()
            hold(5, "Recorded simulated inspection | Human approval for higher-risk actions")
            page.get_by_role("link", name="Driver mode", exact=True).click()
            expect(page.locator("#driver-title")).to_be_visible()
            hold(5, "HealthCar | Turning complex data into understandable guidance")
            if errors:
                raise RuntimeError("Browser errors: " + repr(errors))
        finally:
            context.close()
            browser.close()
        shutil.copyfile(video_path, out / "HealthCar-Demo.webm")

    def stamp(seconds):
        ms = int(seconds * 1000)
        hours, ms = divmod(ms, 3600000)
        minutes, ms = divmod(ms, 60000)
        secs, ms = divmod(ms, 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"

    (out / "HealthCar-Demo.srt").write_text(
        "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{caption}" for i, (a, b, caption) in enumerate(cues, 1)) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
