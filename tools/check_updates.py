"""Exercise PWA updates without publishing. Run python tools/check_updates.py --browser both."""

import argparse
import os
import re
import sys
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from check_reader import ROOT, Handler, expect_progress, open_book


CURRENT = re.search(r"const APP_VERSION = '([\d.]+)'", (ROOT / "app.js").read_text(encoding="utf-8"))[1]
major, minor, patch_number = CURRENT.split(".")
NEXT = f"{major}.{minor}.{int(patch_number) + 1}"


class ReleaseHandler(Handler):
    """Serve two sets of responses on the same origin. No source files are changed."""

    def handle(self):
        try:
            super().handle()
        except ConnectionError:
            # The injected 404 causes cache.addAll to cancel parallel downloads.
            if not self.server.missing.is_set():
                raise

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.server.broken and path == "/data/four.js":
            self.server.missing.set()
            self.send_error(404)
            return
        if path not in ("/app.js", "/sw.js"):
            return super().do_GET()
        if path == "/sw.js":
            self.server.checked.set()
        source = (ROOT / path[1:]).read_text(encoding="utf-8")
        body = source.replace(CURRENT, self.server.release).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@contextmanager
def deployment():
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(ReleaseHandler, directory=str(ROOT))) as server:
        server.release = CURRENT
        server.broken = False
        server.checked = Event()
        server.missing = Event()
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server
        finally:
            server.shutdown()


def open_settings(page, version):
    page.locator("#reader [data-action=settings]").tap()
    expect(page.locator("#app-version")).to_contain_text(version)
    expect(page.locator("#check-updates")).to_be_enabled()


def start_reading(page, server):
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_function("navigator.serviceWorker.controller?.state === 'activated'")
    page.locator("[data-action=add]").tap()
    page.locator('#editor input[type=text]').fill("自訂測試")
    page.locator("#editor textarea").fill("南無阿彌陀佛")
    page.locator('#editor [type=submit]').tap()
    open_book(page, "amitabha")
    page.locator("#progress").fill("1000")
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()
    open_book(page, "diamond")
    page.locator("#reader-star").tap()
    page.locator("#toggle-zhuyin").tap()
    page.locator("#speed").fill("23")
    page.locator("#progress").fill("400")
    expect_progress(page, 0.4)
    open_settings(page, CURRENT)
    assert page.evaluate("""() => {
        const key = Object.keys(localStorage).find(k => k.startsWith('sutra.journal.'));
        const entry = JSON.parse(localStorage.getItem(key))[0];
        sessionStorage.setItem('test.firstReading', JSON.stringify({key, entry}));
        return entry.book === 'amitabha' && entry.completed && entry.ms > 0;
    }""")


def check_restored(page, version):
    assert page.url.endswith("#read/diamond"), page.url
    page.locator("#reader").wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    expect_progress(page, 0.4)
    expect(page.locator("#speed")).to_have_value("23")
    for control in ("#reader-star", "#toggle-zhuyin"):
        expect(page.locator(control)).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#sutra")).to_contain_text("應化非真分第三十二")
    assert page.evaluate("JSON.parse(localStorage.getItem('sutra.books'))[0].sections[0].paragraphs[0]") == "南無阿彌陀佛"
    assert page.evaluate("""() => {
        const {key, entry} = JSON.parse(sessionStorage.getItem('test.firstReading'));
        return localStorage.getItem(key) === JSON.stringify([entry]) &&
            !!localStorage.getItem('sutra.unfinished.diamond');
    }"""), "lost the original reading session after updating or offline reload"
    open_settings(page, version)


def check_upgrade(page, server):
    button = page.locator("#check-updates")
    status = page.locator("#update-status")
    server.checked.clear()
    button.tap()
    expect(status).to_contain_text("已是最新版本", timeout=15000)
    assert server.checked.is_set(), "no revalidation of sw.js"
    expect(button).to_be_enabled()

    page.context.set_offline(True)
    try:
        button.tap()
        expect(status).to_contain_text(re.compile("離線|網路"), timeout=15000)
        expect(page.locator("#app-version")).to_contain_text(CURRENT)
    finally:
        page.context.set_offline(False)
    expect(button).to_be_enabled()

    server.release = NEXT
    server.checked.clear()
    # The app must reload on its own, without the user refreshing the page.
    with page.expect_event("load", timeout=25000):
        button.tap()
    assert server.checked.is_set(), "new worker was not requested"
    check_restored(page, NEXT)
    print("  latest, offline check, automatic upgrade and preserved reading state OK")


def check_broken_release(page, server):
    server.release = NEXT
    server.broken = True
    button = page.locator("#check-updates")
    button.tap()
    assert server.missing.wait(10), "install did not request the missing scripture"
    expect(button).to_be_enabled(timeout=20000)
    expect(page.locator("#update-status")).to_contain_text("更新未完成")
    expect(page.locator("#app-version")).to_contain_text(CURRENT)
    page.wait_for_function("""async () => {
        const reg = await navigator.serviceWorker.getRegistration();
        return reg?.active?.state === 'activated' && !reg.installing && !reg.waiting;
    }""")


def check_background_release(page, server):
    # An open reader can be running the old bundle with a newer active worker.
    server.release = NEXT
    page.evaluate("""async () => {
        const reg = await navigator.serviceWorker.getRegistration();
        await new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error('No controller change')), 20000);
            navigator.serviceWorker.addEventListener('controllerchange', () => {
                clearTimeout(timer);
                resolve(true);
            }, {once:true});
            reg.update().catch(reject);
        });
    }""")
    expect(page.locator("#app-version")).to_contain_text(CURRENT)
    with page.expect_event("load", timeout=25000):
        page.locator("#check-updates").tap()
    check_restored(page, NEXT)


def run(engine):
    print(engine, flush=True)
    cache = ROOT / "work" / "browsers" if engine == "webkit" else Path.home() / "AppData/Local/ms-playwright"
    env = {}
    if sys.platform == "win32" and cache.is_dir() and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(cache)
    with patch.dict(os.environ, env), sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        try:
            for scenario, expected in [(check_upgrade, NEXT), (check_broken_release, CURRENT),
                                       (check_background_release, NEXT)]:
                page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                page.set_default_timeout(15000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                with deployment() as server:
                    start_reading(page, server)
                    scenario(page, server)
                # A stopped server plus no-store headers rule out network and HTTP cache.
                page.reload()
                assert page.evaluate("!!navigator.serviceWorker.controller"), "uncontrolled offline page"
                check_restored(page, expected)
                assert not errors, errors
                page.context.close()
                print(f"  {scenario.__name__}: offline reload on {expected} OK")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for filename in ("app.js", "sw.js"):
        assert CURRENT in (ROOT / filename).read_text(encoding="utf-8"), f"check version in {filename}"
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name)
