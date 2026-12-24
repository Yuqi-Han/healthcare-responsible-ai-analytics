from playwright.sync_api import sync_playwright
import sys, os, csv
from pipeline import SITE
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial

with (SITE / "checks.csv").open() as f:
    holds = sum(r["status"] == "Hold" for r in csv.DictReader(f))


def records(name):
    with (SITE / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def hits(name):
    return next(
        r["hits"]
        for r in records("topk")
        if r["split"] == "Monitor" and r["model"] == name
    )


server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(SITE))
)
Thread(target=server.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_BIN") or None)
    t = b.new_page()
    t.set_default_timeout(12000)
    errors = []
    t.on("pageerror", lambda err: errors.append(str(err)))
    t.goto(f"http://127.0.0.1:{server.server_port}/")
    for w in [1440, 390]:
        t.set_viewport_size({"width": w, "height": 1020})
        for i in [*range(23), *range(24, 36), 23]:
            t.locator(f'nav button[data-page="{i}"]').click()
            assert t.locator("article").count() and not errors, (i, errors)
            assert t.evaluate("document.body.scrollWidth<=innerWidth"), (w, i)
            if i == 0 and w == 1440 and "--capture" in sys.argv:
                t.screenshot(path="overview.png")
            if i in (8, 9):
                t.select_option("#split", "Test")
                t.select_option("#method", "XGBoost")
                assert t.locator("svg.chart").count()
            if i == 10:
                t.fill("#slider", "1000000")
                assert "100.0000%" in t.inner_text("#pct")
                t.click("#reset")
                assert next(
                    r["requested"]
                    for r in records("capacity")
                    if r["split"] == "Monitor"
                ) in t.inner_text("#impact")
            if i == 12:
                t.select_option("#filter", index=1)
            if i == 15:
                t.select_option("#sample", index=21)
                assert "base margin" in t.inner_text("#why")
            if i == 17:
                t.select_option("#filter", "Monitor")
                t.fill("#q", "S2025-00000")
                with t.expect_download() as info:
                    t.click("#export")
                with info.value.path().open() as f:
                    assert len(list(csv.DictReader(f))) == 1
                t.locator("td button").first.click()
                assert t.locator("dialog").is_visible()
                t.keyboard.press("Escape")
            if i == 19:
                t.select_option("#filter", "Hold")
                assert str(holds) + " results" in t.inner_text("#count")
            if i == 31:
                assert hits("Calibrated") in t.inner_text("#impact")
                t.select_option("#candidate", "Logistic")
                assert hits("Logistic") in t.inner_text("#impact")
                t.select_option("#cohort", "Repaired")
                assert "NaN" not in t.inner_text("#impact")
                t.fill("#budget", "100")
                assert "100 staffed slots" in t.inner_text("#impact")
            if i == 33:
                t.select_option("#feature", "visits")
                assert t.locator("#scatter circle").count() == 96
            if i == 34:
                t.select_option("#filter", "Pending")
                assert str(
                    sum(r["label_state"] == "Pending" for r in records("monthly"))
                ) + " results" in t.inner_text("#count")
            if i == 21:
                t.select_option("#filter", "Overflow")
    links = t.locator("a[download]")
    assert links.count() == len(list(SITE.glob("*.csv"))) + 1
    for a in links.all():
        name = a.get_attribute("href")
        resp = t.request.get(f"http://127.0.0.1:{server.server_port}/" + name)
        assert resp.ok and resp.body() == (SITE / name).read_bytes(), name
    for idx in (0, 1, 2, 18, 23, 40):
        with t.expect_download() as info:
            links.nth(idx).click()
        d = info.value
        assert d.path().read_bytes() == (SITE / d.suggested_filename).read_bytes()
    assert not errors, errors
    b.close()
