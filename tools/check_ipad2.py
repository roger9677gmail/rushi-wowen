"""Exercise the tablet UI and offline files on modern WebKit and Chromium.

This checks the service worker path and simulates Application Cache events.
Only legacy Safari can confirm storage and performance on a physical iPad 2.
"""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread

from check_reader import Handler, ROOT, run


PORTRAIT = {"width": 768, "height": 1024}
LANDSCAPE = {"width": 1024, "height": 768}


class TabletHandler(Handler):
    """Serve only the separate /ipad2/ tree, with the HTTP cache disabled."""

    def translate_path(self, path):
        if not path.startswith("/ipad2/"):
            return str(ROOT / "ipad2" / "__not_found__")
        return super().translate_path(path[len("/ipad2"):])


def ready(page):
    page.locator(".status.ready #status").filter(has_text="可離線閱讀").wait_for()
    page.locator("#books [data-id=diamond]").wait_for()
    assert page.locator("#books .book").count() == 9
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def check_update(page, expected):
    page.locator("#home .gear").tap()
    page.locator("#update").tap()
    page.locator("#detail").filter(has_text=expected).wait_for()
    assert "可離線閱讀" in page.locator("#detail").text_content()
    page.locator("[data-action=close]").tap()
    ready(page)


def install(page):
    handler = partial(TabletHandler, directory=str(ROOT / "ipad2"))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/ipad2/"
            page.goto(url)
            ready(page)
            assert page.evaluate("navigator.serviceWorker.ready.then(reg => reg.scope)") == url
            check_update(page, "已是最新版本")
            page.goto("about:blank")
        finally:
            server.shutdown()
    return url


def check_offline_corpus(page):
    # Fetch the files, not the cache inventory. A stale manifest, a missing
    # response, or an HTML fallback in place of a volume must fail the test.
    result = page.evaluate(r"""async () => {
        const index = await (await fetch('data/index.json')).json();
        let volumes = 0, words = 0;
        for (const book of index.books) {
            for (const v of book.volumes) {
                const response = await fetch(v.file);
                const text = await response.text();
                const rows = JSON.parse(text);
                if (!response.ok || new Blob([text]).size !== v.bytes ||
                    rows.length !== v.lines || rows[0][0] !== book.title)
                    throw Error('Invalid offline volume: ' + v.file);
                for (const [line, code, kind] of rows) {
                    const count = (line.match(/[\u3400-\u9fff\uf900-\ufaff\u{20000}-\u{323af}]/gu) || []).length;
                    if (code.length !== count * 2) throw Error('Missing reading: ' + v.file);
                    for (let i = 0; i < code.length; i += 2)
                        if (!index.syllables[parseInt(code.slice(i, i + 2), 36)]) throw Error(v.file);
                    if (kind === 'p') words += count;
                }
                volumes++;
            }
        }
        return [index.books.length, volumes, words];
    }""")
    assert result == [9, 99, 721949], result
    print("  server stopped, offline startup, 9 works, 99 volumes and readings OK")


def check_screen(page):
    width, height = page.viewport_size["width"], page.viewport_size["height"]
    for selector in ("#stage", "#play", "#speed", "#progress", "#toc", "#notes", "#reading .gear"):
        box = page.locator(selector).bounding_box()
        assert box and -1 <= box["x"] < box["x"] + box["width"] <= width + 1, (selector, box)
        assert -1 <= box["y"] < box["y"] + box["height"] <= height + 1, (selector, box)


def check_scroll(page, vertical):
    check_screen(page)
    page.locator("#progress").fill("0")
    title = page.locator("#stage .lr-title").first
    a = title.bounding_box()
    axis = "x" if vertical else "y"
    page.locator("#play").tap()
    page.wait_for_function("LiteReader.position() > 0")
    page.locator("#stage").tap()
    assert page.locator("#play").get_attribute("aria-pressed") == "false"
    b = title.bounding_box()
    assert b and (b[axis] - a[axis]) * (1 if vertical else -1) > 0, (a, b)
    offset = page.evaluate("LiteReader.position()")
    page.wait_for_timeout(250)
    assert page.evaluate("LiteReader.position()") == offset


def check_reading(page):
    page.locator("[data-id=diamond]").tap()
    page.locator("#stage .lr-title").first.wait_for()
    assert "如是我聞" in page.locator("#stage").text_content()
    assert not page.locator("#stage [data-zy]").count()
    page.locator("#notes").tap()
    assert page.locator("#stage [data-zy]").count() > 20
    assert page.locator("#stage [data-zy]").first.get_attribute("data-zy").replace("\n", "") == "ㄐㄧㄣ"
    page.locator("#speed").fill("40")
    assert "4.0" in page.locator("#rate").text_content()
    check_scroll(page, False)
    page.locator("#progress").fill("400")
    pos = page.evaluate("LiteReader.position()")
    assert pos > 0 and page.locator("#percent").text_content() == "40%"
    page.locator("#reading .gear").tap()
    assert page.locator("#phonetic").is_checked()
    page.locator("#size").fill("36")
    page.locator("[data-action=vertical]").tap()
    page.locator("[data-action=close]").tap()
    page.locator(".lr-vertical.lr-notes").wait_for()
    page.set_viewport_size(LANDSCAPE)
    page.wait_for_timeout(350)
    assert page.evaluate("LiteReader.position()") == pos
    assert page.locator(".lr-p").first.evaluate("e => getComputedStyle(e).fontSize") == "36px"
    page.locator(".focus-toggle").tap()
    page.locator("#escape").tap()
    assert page.evaluate("LiteReader.position()") == pos
    check_scroll(page, True)
    page.locator("[data-action=home]").tap()
    print("  portrait, landscape, Zhuyin, direction, speed, pause and focus mode OK")


def check_volumes(page):
    page.locator("[data-id=ksitigarbha]").tap()
    page.locator("#title").filter(has_text="上卷").wait_for()
    page.locator("#progress").fill("999")
    page.locator("#play").tap()
    page.locator("#title").filter(has_text="中卷").wait_for()
    assert page.locator("#play").get_attribute("aria-pressed") == "true"
    page.locator("[data-action=home]").tap()
    page.locator("[data-id=huayan]").tap()
    page.locator("#toc").tap()
    assert page.locator("#volume option").count() == 80
    page.locator("#volume").select_option(value="79")
    chapter = "入法界品第三十九之二十一"
    page.locator("#chapters button").filter(has_text=chapter).tap()
    page.locator("#chapter").filter(has_text=chapter).wait_for()
    assert "卷第八十" in page.locator("#title").text_content()
    page.locator("#progress").fill("650")
    pos = page.evaluate("LiteReader.position()")
    page.locator("[data-action=home]").tap()
    page.reload()
    ready(page)
    page.locator("[data-id=huayan]").tap()
    page.locator(".lr-vertical.lr-notes").wait_for()
    assert "卷第八十" in page.locator("#title").text_content()
    assert page.locator("#speed").input_value() == "40"
    assert page.locator("#size").input_value() == "36"
    assert page.locator("#percent").text_content() == "65%"
    assert page.evaluate("LiteReader.position()") == pos
    print("  continuous reading, jump to volume 80, offline reload and saved position OK")


def check_appcache_events(page):
    # Keep the actual worker serving the offline files but expose only Safari
    # 9's interface to the page. Verify the UI, not the mock's storage.
    page.add_init_script("""(() => {
        const cache = Object.assign(new EventTarget(), {
            UNCACHED: 0, IDLE: 1, CHECKING: 2, DOWNLOADING: 3, UPDATEREADY: 4, OBSOLETE: 5,
            status: sessionStorage.swapped ? 1 : 0,
            emit(name, state) {
                this.status = this[state];
                this.dispatchEvent(new ProgressEvent(name, {loaded: 1, total: 2}));
            },
            update() { this.emit('checking', 'CHECKING'); },
            swapCache() { sessionStorage.swapped = 'yes'; }
        });
        Object.defineProperty(window, 'applicationCache', {value: cache});
        Object.defineProperty(navigator, 'serviceWorker', {value: undefined});
    })()""")
    page.reload()
    page.locator("#home .gear").tap()
    button = page.locator("#update")
    status = page.locator("#status")
    page.evaluate("applicationCache.emit('error', 'UNCACHED')")
    assert status.text_content() == "尚未離線" and button.text_content() == "重試下載"
    with page.expect_navigation():
        button.tap()
    page.evaluate("applicationCache.emit('progress', 'DOWNLOADING')")
    assert "50%" in status.text_content() and button.is_disabled()
    page.evaluate("applicationCache.emit('cached', 'IDLE')")
    ready(page)
    page.locator("#home .gear").tap()
    for event, state, result in (("noupdate", "IDLE", "已是最新版本"),
                                 ("error", "IDLE", "未能檢查更新"),
                                 ("updateready", "UPDATEREADY", "已下載新版")):
        button.tap()
        assert page.evaluate("applicationCache.status === applicationCache.CHECKING")
        if event == "updateready":
            page.evaluate("applicationCache.emit('downloading', 'DOWNLOADING')")
            assert button.is_disabled()
        page.evaluate("args => applicationCache.emit(...args)", [event, state])
        assert result in page.locator("#detail").text_content()
        assert "ready" in page.locator(".status").get_attribute("class").split()
    assert button.text_content() == "套用更新"
    with page.expect_navigation():
        button.tap()
    ready(page)
    assert page.evaluate("sessionStorage.swapped === 'yes'")
    assert "卷第八十" in page.locator("#place").text_content()
    print("  simulated AppCache retry, progress, no update, errors and swap on reload OK")


def check_ipad2(page):
    page.set_viewport_size(PORTRAIT)
    url = install(page)
    page.goto(url)
    ready(page)
    assert page.evaluate("!!navigator.serviceWorker.controller")
    check_offline_corpus(page)
    check_update(page, "未能檢查更新")
    check_reading(page)
    check_volumes(page)
    check_appcache_events(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_ipad2)
