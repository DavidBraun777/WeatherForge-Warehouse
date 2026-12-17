"""Validate all 48 scenarios, then exercise the actual local Shiny server in Chromium."""
from contextlib import contextmanager
import csv
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright, expect

from app import CASES, HERE


def verify_calculations():
    source = json.loads((HERE.parent / "data/serving.json").read_text(encoding="utf-8"))
    for (hazard, month), rows in CASES.items():
        groups = {g["county_fips"]: g for g in source["rows"] if g["hazard"] == hazard}
        remaining = {key: sum(n for i, n in enumerate(g["months"], 1) if i != int(month))
                     for key, g in groups.items()}
        assert len(groups) == len(rows) == 80
        assert set(groups) == {r.county_fips for r in rows}
        for row in rows:
            g = groups[row.county_fips]
            assert row.annual_rank == g["county_rank"]
            assert row.annual_events == g["reported_events"]
            assert row.omitted_events == g["months"][int(month) - 1]
            n = remaining[row.county_fips]
            assert row.remaining_events == n
            expected = (1 + sum(other > n for other in remaining.values())) if n else None
            assert row.scenario_rank == expected


@contextmanager
def local_server():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, str(HERE / "app.py"), "--port", str(port)])
    try:
        deadline = time.monotonic() + 20
        while True:
            if process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("Shiny failed to start")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        for headers in ({"Host": "remote.invalid"}, {"Origin": "https://remote.invalid"}):
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                connection.request("GET", "/", headers=headers)
                assert connection.getresponse().status == 403
            finally:
                connection.close()
        yield f"http://127.0.0.1:{port}"
    finally:
        process.terminate()
        process.wait(timeout=10)


def check_ui(page, base):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("websocket", lambda ws: errors.append(ws.url)
            if not ws.url.startswith(base.replace("http:", "ws:") + "/") else None)

    def only_local(route):
        if route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            errors.append(route.request.url)
            route.abort()

    page.route("**/*", only_local)
    page.set_default_timeout(10000)
    page.goto(base)
    el = page.locator
    expect(el("#distribution h2")).to_have_text("9 of 76 reports remain")
    expect(el("#rankings .leader th")).to_have_text(["Marshall", "Wabasha", "Winona"])
    expect(el('[data-fips="27137"] strong')).to_have_text(["32", "32", "0"])
    with page.expect_download() as event:
        el("#download").click()
    with Path(event.value.path()).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 80 and sum(int(r["remaining_events"]) for r in rows) == 9
    assert {r["omitted_month"] for r in rows} == {"6"}
    assert all(not r["scenario_rank"] for r in rows if r["remaining_events"] == "0")
    el("#hazard").select_option("thunderstorm wind")
    el("#month").select_option("8")
    expect(el("#distribution h2")).to_have_text("257 of 363 reports remain")
    expect(el("#rankings .leader th")).to_have_text(["Fillmore", "St. Louis"])
    el("#county_b").select_option("27137")
    expect(el("#comparison")).to_contain_text("Select a different county")
    el("#county_a").select_option("27053")
    expect(el('[data-fips="27053"] strong')).to_have_text(["31", "20", "11"])
    el("summary").click()
    expect(el("pre")).to_contain_text("RANK() OVER")
    for width in (1280, 860, 390, 320):
        page.set_viewport_size({"width": width, "height": 840})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    assert not errors, errors


if __name__ == "__main__":
    verify_calculations()
    with local_server() as url, sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        check_ui(browser.new_page(), url)
        browser.close()
    print("PASS | 48 scenarios, 3,840 ranks, local requests, responsive Shiny UI and CSV")
