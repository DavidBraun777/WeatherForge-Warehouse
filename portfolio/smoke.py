"""Exercise the actual standalone HTML in Chromium. See README.md for setup."""
import csv
import json
from pathlib import Path
import os

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent


def exercise(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: errors.append(req.url) if req.url.startswith("http") else None)
    page.set_default_timeout(5000)
    page.goto((BASE / "index.html").as_uri())
    el = page.locator
    data = json.loads(el("#records").text_content())["atlas"]
    assert data == json.loads((BASE / "data/serving.json").read_text(encoding="utf-8"))
    assert el(".county[data-fips]").count() == 87
    assert el('.county[fill="url(#hatch)"]').count() == 7
    assert el(".metric strong").inner_text() == "32"
    assert el(".rank").count() == 6
    el("#ties").check()
    assert el(".rank.lost b").all_text_contents() == ["Winona"]
    el("#compare").click()
    assert el(".metric strong").all_text_contents() == ["32", "5"]
    el('[data-month="6"]').click()
    assert el("#month").input_value() == "6"
    el('[data-month="0"]').click()
    assert el("#month").input_value() == "0"
    el("#compare").click()
    el("#zoomIn").click()
    assert el("#map").get_attribute("viewBox") != "0 0 500 550"
    el("#fit").click()
    county = el('[data-fips="27061"]')
    county.hover()
    assert "Itasca" in el("#tip").inner_text()
    county.click()
    assert el("#primary").input_value() == "27061"
    for fill, value in (("url(#hatch)", "—"), ("#fdfdf9", "0")):
        fips = el(f'.county[fill="{fill}"]').first.get_attribute("data-fips")
        el("#primary").select_option(fips)
        assert el(".metric strong").inner_text() == value
    el("#expand").click()
    assert el(".rank").count() == 80
    el("#expand").click()
    for hazard in sorted({r["hazard"] for r in data["rows"]}):
        el(f'[data-hazard="{hazard}"]').click()
        subset = [r for r in data["rows"] if r["hazard"] == hazard]
        assert el(".rank").count() == sum(r["county_rank"] <= 5 for r in subset)
        for month in range(1, 13):
            el("#month").select_option(str(month))
            expected = sum(r["months"][month - 1] for r in subset)
            assert int(el("#summaryStrip strong").first.inner_text()) == expected
            assert el("#ranking .empty").is_visible() == (expected == 0)
        el("#month").select_option("0")

    for button, size in (("annual", 320), ("monthly", 3840), ("json", None)):
        el(".download summary").click()
        with page.expect_download() as result:
            el(f"#{button}Download").click()
        download = result.value
        assert download.suggested_filename.startswith(data["snapshot_id"] + "_")
        with download.path().open(encoding="utf-8", newline="") as f:
            if size:
                rows = list(csv.DictReader(f))
                assert len(rows) == size and sum(int(r["reported_events"]) for r in rows) == 809
            else:
                assert json.load(f) == data

    for width in (1370, 1024, 820, 390, 320):
        page.set_viewport_size({"width": width, "height": 850})
        for view in ("explore", "lineage", "replay"):
            el(f'[data-view="{view}"]').click()
            el(f"#{view}").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if view == "lineage":
                for i in range(4):
                    el("#stages button").nth(i).click()
                    for a in el("#stageDetail a").all():
                        path = a.get_attribute("href").split("/blob/")[1].split("/", 1)[1]
                        assert (BASE.parent / path).is_file()
            if view == "replay":
                for i, events in enumerate((32, 32, 31, 32)):
                    el("#phases button").nth(i).click()
                    assert str(events) in el("#testMap").get_attribute("aria-label")
                    assert el("#replayBody tr.changed").count() == (4 if i == 2 else 0)
    el("#play").click()
    assert "Pause" in el("#play").inner_text()
    el("#play").click()
    assert el("#phases button").first.get_attribute("aria-pressed") == "true"
    el("#play").click()
    el('#phases button:last-child[aria-pressed="true"]').wait_for(timeout=15000)
    assert el("#play").inner_text().strip() == "Play again"
    assert not errors, errors
    print("PASS | all hazard-month filters, map, ties, downloads, lineage, replay and five widths")


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        exercise(browser.new_page())
        browser.close()
