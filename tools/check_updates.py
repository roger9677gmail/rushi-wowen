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

from check_reader import ROOT, Handler, expect_movement, expect_progress, open_book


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
        version = CURRENT if self.server.stale and path == "/app.js" else self.server.release
        body = source.replace(CURRENT, version).encode("utf-8")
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
        server.stale = False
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
    expect(page.locator(".auto-update")).to_have_text("自動更新")
    expect(page.locator("#check-updates")).to_have_count(0)


def start_reading(page, server):
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_function("navigator.serviceWorker.controller?.state === 'activated'")
    page.wait_for_function("!updateBusy")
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


def close_settings(page):
    page.locator("#sheet header [data-action=close]").tap()
    expect(page.locator("#sheet")).not_to_be_visible()


def check_home_upgrade(page):
    page.wait_for_function("version => typeof APP_VERSION !== 'undefined' && APP_VERSION === version",
                           arg=NEXT, timeout=25000)
    page.wait_for_function("!updateBusy")
    expect(page.locator("#shelf")).to_be_visible()
    assert page.evaluate("sessionStorage.getItem('sutra.upgrade') === null")
    open_book(page, "diamond")
    check_restored(page, NEXT)


def check_upgrade(page, server):
    status = page.locator("#update-status")
    page.context.set_offline(True)
    try:
        expect(status).to_contain_text("離線")
        expect(page.locator("#app-version")).to_contain_text(CURRENT)
        server.release = NEXT
        server.checked.clear()
    finally:
        page.context.set_offline(False)
    expect(status).to_contain_text("已下載", timeout=25000)
    assert server.checked.is_set(), "new worker was not requested"
    close_settings(page)
    expect_progress(page, 0.4)
    page.locator("[data-action=back]").tap()
    check_home_upgrade(page)
    print("  reconnect, deferred automatic upgrade and preserved reading state OK")


def check_broken_release(page, server):
    server.release = NEXT
    server.broken = not server.stale
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#update-status")).to_contain_text("更新未完成", timeout=25000)
    assert server.stale or server.missing.is_set(), "install did not request the missing scripture"
    expect(page.locator("#app-version")).to_contain_text(CURRENT)
    assert page.evaluate("""async () => {
        const reg = await navigator.serviceWorker.getRegistration();
        return reg?.active?.state === 'activated' && !reg.installing && !reg.waiting;
    }""")


def check_stale_release(page, server):
    server.stale = True
    check_broken_release(page, server)
    assert page.evaluate("v => caches.has('rushi-wowen-' + v)", CURRENT)
    assert not page.evaluate("v => caches.has('rushi-wowen-' + v)", NEXT)


def check_background_release(page, server):
    # An open reader can be running the old bundle with a newer active worker.
    close_settings(page)
    page.locator("#play").tap()
    expect_movement(page)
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
    page.wait_for_function("version => downloaded === version", arg=NEXT)
    assert page.evaluate("version => APP_VERSION === version", CURRENT)
    expect_movement(page)
    page.locator("[data-action=back]").tap()
    check_home_upgrade(page)


def check_draft(page, server):
    close_settings(page)
    page.locator("[data-action=back]").tap()
    page.locator("[data-action=add]").tap()
    page.locator('#editor input[type=text]').fill("未儲存的經文")
    page.locator("#editor textarea").fill("如是我聞")
    server.release = NEXT
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))")
    page.wait_for_function("version => downloaded === version", arg=NEXT, timeout=25000)
    expect(page.locator("#editor textarea")).to_have_value("如是我聞")
    page.locator('#editor [type=submit]').tap()
    check_home_upgrade(page)
    assert page.evaluate("JSON.parse(localStorage.getItem('sutra.books'))[1].title") == "未儲存的經文"


def check_foreground(page, server):
    close_settings(page)
    page.locator("[data-action=back]").tap()
    page.locator('nav [data-tab=favorites]').tap()
    server.release = NEXT
    server.checked.clear()
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    check_home_upgrade(page)
    assert server.checked.is_set()
    assert page.evaluate("tab === 'favorites'")


def check_startup(page, server):
    close_settings(page)
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()
    server.release = NEXT
    # Start on the cached home page and let the app finish upgrading on its own.
    page.reload(wait_until="commit")
    check_home_upgrade(page)


def check_loading(page, server):
    close_settings(page)
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()
    # Hold the lazy load so the new worker takes over before the reader is visible.
    page.evaluate("""() => {
        const original = loadCanonText;
        const hold = new Promise(resolve => window.finishLoading = resolve);
        loadCanonText = () => hold.then(original);
    }""")
    page.locator('.book-card [data-open="fahua"]').tap()
    server.release = NEXT
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function("version => downloaded === version", arg=NEXT, timeout=25000)
    page.evaluate("window.finishLoading()")
    expect(page.locator("#sutra h1")).to_have_text("妙法蓮華經", timeout=15000)
    assert page.evaluate("version => APP_VERSION === version", CURRENT)
    page.locator("[data-action=back]").tap()
    check_home_upgrade(page)


def run(engine):
    print(engine, flush=True)
    cache = ROOT / "work" / "browsers" if engine == "webkit" else Path.home() / "AppData/Local/ms-playwright"
    env = {}
    if sys.platform == "win32" and cache.is_dir() and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(cache)
    with patch.dict(os.environ, env), sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        try:
            for scenario, expected in [(check_startup, NEXT), (check_loading, NEXT),
                                       (check_upgrade, NEXT), (check_foreground, NEXT),
                                       (check_background_release, NEXT), (check_draft, NEXT),
                                       (check_broken_release, CURRENT), (check_stale_release, CURRENT)]:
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
