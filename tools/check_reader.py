"""Mobile PWA smoke test. Run python tools/check_reader.py --browser both."""

import argparse
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
BOOKS = {
    "diamond": ("法會因由分第一", "應化非真分第三十二"),
    "medicine": ("藥師琉璃光如來", "信受奉行"),
    "amitabha": ("阿彌陀佛", "作禮而去"),
    "lotus": ("爾時無盡意菩薩", "三藐三菩提心"),
    "samantabhadra": ("普賢菩薩摩訶薩", "普願沈溺諸眾生", "信受奉行"),
    "ksitigarbha": ("忉利天宮神通品第一", "囑累人天品第十三", "合掌而退"),
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        # The offline navigation must use the app cache, not the HTTP cache.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def open_book(page, book):
    page.locator(f'.book-card [data-open="{book}"]').first.tap()
    page.locator("#sutra").wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    text = "".join(page.locator("#sutra").inner_text().split())
    for phrase in BOOKS[book]:
        assert phrase in text, f"{book} missing {phrase}"
    assert page.locator("#viewport").evaluate("el => el.scrollHeight > el.clientHeight && el.clientHeight > 0")


def check_width(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "page overflow"
    for selector in ("#viewport", "#play", "#speed", "#progress", "[data-action=back]"):
        box = page.locator(selector).bounding_box()
        size = page.viewport_size
        assert box and -1 <= box["x"] < box["x"] + box["width"] <= size["width"] + 1, (selector, box)
        assert -1 <= box["y"] < box["y"] + box["height"] <= size["height"] + 1, (selector, box)


# Track the rendered page relative to its reading edge, independently of
# which part of the motion the browser reports as a native scroll.
READING_DISTANCE = """() => {
    const view = document.querySelector('#viewport');
    const frame = view.getBoundingClientRect();
    const text = view.querySelector('#sutra').getBoundingClientRect();
    return getComputedStyle(view).writingMode === 'vertical-rl'
        ? text.right - frame.right : frame.top - text.top;
}"""


def expect_movement(page, pixels=2):
    target = page.evaluate(READING_DISTANCE) + pixels
    page.wait_for_function(f"target => ({READING_DISTANCE})() > target", arg=target, timeout=5000)


def paused_position(page):
    # At rest the native scroll position must match the visible page.
    native = page.locator("#viewport").evaluate("v => v.scrollTop - v.scrollLeft")
    visible = page.evaluate(READING_DISTANCE)
    assert abs(native - visible) <= 1, ("Position mismatch after pause", native, visible)
    return native


def speed_sample(page, ms=1000):
    # Use measured elapsed time so slow CI frames do not inflate the result.
    return page.evaluate(f"""async ms => {{
        const distance = {READING_DISTANCE};
        const origin = distance(), start = performance.now();
        await new Promise(resolve => setTimeout(resolve, ms));
        return (distance() - origin) * 1000 / (performance.now() - start);
    }}""", ms)


def expect_progress(page, fraction):
    page.wait_for_function("""target => {
        const el = document.querySelector('#viewport');
        return Math.abs(el.scrollTop / (el.scrollHeight - el.clientHeight) - target) < 0.02;
    }""", arg=fraction)


def install(page):
    # WebKit's simulated offline mode can block the service worker itself.
    # Shut down the server instead, then reload from the installed cache.
    handler = partial(Handler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.locator(".book-card [data-open=diamond]").first.wait_for()
            page.wait_for_function("navigator.serviceWorker.controller?.state === 'activated'")
        finally:
            server.shutdown()


def check_contents(page, book):
    if book == "samantabhadra":
        targets = ["三、廣修供養", "十、普皆迴向", "普賢廣大願王清淨偈"]
    elif book == "ksitigarbha":
        targets = ["地獄名號品第五", "校量布施功德緣品第十", "囑累人天品第十三"]
    else:
        return
    for title in targets:
        page.locator("#chapter-name").tap()
        if book == "ksitigarbha":
            assert page.locator("#panel h3.volume").all_text_contents() == ["上卷", "中卷", "下卷"]
            assert page.locator("#panel [data-anchor]").count() == 14
        else:
            assert page.locator("#panel [data-anchor]").count() == 15
        page.locator("#panel [data-anchor]").filter(has_text=title).tap()
        assert page.locator("#chapter-name").text_content() == title, title
    page.locator("#chapter-name").tap()
    assert page.locator("#panel .active").text_content().strip() == targets[-1]
    page.locator('#panel [data-anchor="0"]').tap()
    expect_progress(page, 0)


def check_reader(page):
    install(page)
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller"), "offline page uncontrolled"
    for book in ("medicine", "amitabha", "lotus", "samantabhadra", "ksitigarbha", "diamond"):
        page.locator(".book-card [data-open=diamond]").first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "shelf overflow"
        open_book(page, book)
        check_width(page)
        check_contents(page, book)
        if book == "amitabha":
            page.locator("#progress").fill("990")
            for _ in range(2):
                page.locator("[data-action=focus]:visible").tap()
                assert page.locator("#percent").text_content() == "99%"
            page.locator("#progress").fill("0")
        if book != "diamond":
            page.locator("[data-action=back]").tap()

    page.set_viewport_size({"width": 390, "height": 844})
    check_width(page)
    speed = page.locator("#speed")
    assert speed.input_value() == "10"
    page.locator("#play").tap()
    expect_movement(page)
    slow = speed_sample(page)
    speed.fill("40")
    fast = speed_sample(page)
    page.locator("#play").tap()
    assert slow > 0 and fast > 1.8 * slow, (slow, fast)
    position = paused_position(page)
    assert abs(speed_sample(page, 500)) < 1, "scrolling continued after pause"
    assert paused_position(page) == position
    print(f"  speed {slow:.1f} -> {fast:.1f} px/s, pause OK")

    page.locator("#progress").fill("400")
    expect_progress(page, 0.4)
    rail = page.locator("#progress")
    left = rail.bounding_box()["x"]
    for value in ("100", "350", "700", "940", "400"):
        rail.fill(value)
        assert abs(rail.bounding_box()["x"] - left) < 1, "unstable progress slider"
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()
    page.reload()
    open_book(page, "diamond")
    expect_progress(page, 0.4)
    print("  offline reload, six short works, contents, mobile layout and saved progress OK")


def check_zhuyin(page):
    toggle = page.locator("#toggle-zhuyin")
    root = page.locator("#sutra")
    assert toggle.get_attribute("aria-pressed") == "false"
    chapter = page.locator("#chapter-name").inner_text()
    original = root.text_content()
    toggle.tap()
    assert root.text_content() == original
    assert page.locator("#chapter-name").inner_text() == chapter
    assert toggle.get_attribute("aria-pressed") == "true"
    page.reload()
    page.locator("#reader").wait_for()
    assert toggle.get_attribute("aria-pressed") == "true"
    page.locator("#play").tap()
    assert speed_sample(page, 600) > 1
    toggle.tap()
    assert page.locator("#play").get_attribute("aria-pressed") == "true"
    assert speed_sample(page, 500) > 1
    page.locator("#play").tap()
    assert not root.locator("[data-zy]").count()
    page.locator("#reader [data-action=settings]").tap()
    page.locator("[data-check=zhuyin]").check()
    assert page.locator(".sample [data-zy]").count() == 4
    page.locator("#sheet header [data-action=close]").tap()
    page.set_viewport_size({"width": 320, "height": 568})
    samples = {
        "diamond": ("般若", "ㄅㄛ ㄖㄜˇ", 5454),
        "medicine": ("薄伽梵", "ㄅㄛˊ ㄑㄧㄝˊ ㄈㄢˋ", 5411),
        "amitabha": ("迦葉", "ㄐㄧㄚ ㄕㄜˋ", 1876),
        "lotus": ("無盡意", "ㄨˊ ㄐㄧㄣˋ ㄧˋ", 2090),
        "samantabhadra": ("普賢行願", "ㄆㄨˇ ㄒㄧㄢˊ ㄏㄥˋ ㄩㄢˋ", 5502),
        "ksitigarbha": ("實叉難陀", "ㄕˊ ㄔㄚ ㄋㄢˊ ㄊㄨㄛˊ", 17072),
    }
    for book, (phrase, expected, count) in samples.items():
        if book != "diamond":
            open_book(page, book)
        check_width(page)
        assert root.locator("[data-zy]").count() == count
        assert root.evaluate("""(el, [phrase, expected]) => {
          const symbols = Array.from(el.querySelectorAll('[data-zy]'));
          const text = symbols.map(s => s.textContent).join('');
          const i = text.indexOf(phrase);
          if (i < 0 || symbols.slice(i, i+phrase.length)
                .map(s => s.dataset.zy + s.dataset.tone).join(' ') !== expected) return false;
          if (el.scrollWidth > el.clientWidth + 1) return false;
          const near = el.querySelectorAll('header [data-zy], .noted [data-zy]');
          if (!near.length || near.length >= symbols.length) return false;
          const far = el.querySelector('[data-part]:not(.noted) [data-zy]');
          if (!far || getComputedStyle(far, '::before').content !== 'none') return false;
          return Array.from(near).every(s => {
            const box = s.getBoundingClientRect();
            const note = getComputedStyle(s, '::before');
            const width = parseFloat(note.width);
            const left = box.width - parseFloat(note.right) - width;
            const center = parseFloat(note.marginTop) + parseFloat(note.lineHeight) * s.dataset.zy.length / 2;
            return note.content.includes(s.dataset.zy) && width > 0 && left >= box.width * .52
              && left + width <= box.width + 1 && Math.abs(center) < 2;
          });
        }""", [phrase, expected]), book
        check_contents(page, book)
        if book == "ksitigarbha":
            page.locator("#play").tap()
            assert speed_sample(page, 1000) > 1
            page.locator("#play").tap()
        page.locator("[data-action=back]").tap()
        page.locator("#shelf").wait_for()
    page.locator("[data-action=search]").tap()
    page.locator("#query").fill("夢幻泡影")
    page.locator("#results [data-match]").first.tap()
    assert root.locator("mark [data-zy]").count() == 4
    toggle.tap()
    assert root.locator("mark").inner_text() == "夢幻泡影"
    print("  offline readings, alignment, controls, search and persistence OK")


def run(engine, test=None):
    print(engine, flush=True)
    cache = ROOT / "work" / "browsers" if engine == "webkit" else Path.home() / "AppData/Local/ms-playwright"
    env = {}
    if sys.platform == "win32" and cache.is_dir() and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(cache)
    with patch.dict(os.environ, env), sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        try:
            page = browser.new_page(viewport={"width": 320, "height": 568}, is_mobile=True, has_touch=True)
            page.set_default_timeout(25000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            if test:
                test(page)
            else:
                check_reader(page)
                check_zhuyin(page)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name)
