"""Offline reading journal tests. Run python tools/check_journal.py --browser both."""

import argparse
import re

from playwright.sync_api import expect

from check_reader import install, open_book, run


def at(page, local_time):
    # Freeze wall time only, so taps, animations and native dialog events still run.
    page.clock.set_fixed_time(local_time + ":00")


def back(page):
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()


def readings(page, month):
    rows = page.evaluate("m => JSON.parse(localStorage.getItem('sutra.journal.' + m) || '[]')", month)
    assert len({row["id"] for row in rows}) == len(rows), rows
    assert all((row["ms"] is None) == bool(row.get("legacy")) for row in rows), rows
    return [(row["day"], row["book"], None if row["ms"] is None else row["ms"] / 60000)
            for row in sorted(rows, key=lambda r: r["start"])]


def check_summary(page, *metrics):
    summary = "".join(page.locator(".journal-summary").inner_text().split())
    assert all(metric in summary for metric in metrics), summary
    assert not re.search("NaN|Infinity", page.locator(".journal").inner_html())


def close_sheet(page, action):
    # The dialog's native close event can run after the tap has returned.
    page.evaluate("""() => {
        window.sheetClosed = new Promise(resolve =>
            document.querySelector('#sheet').addEventListener('close', () => resolve(true), {once: true}));
    }""")
    action()
    page.wait_for_function("window.sheetClosed")


def check_journal(page):
    install(page)
    at(page, "2026-12-30T06:15")
    # Recreate an older installation in this isolated browser context.
    page.evaluate("""() => {
        localStorage.setItem('sutra.history', JSON.stringify({
            medicine: {time: +new Date(2026, 10, 30, 5, 15), index: 0, section: 0, percent: 100},
            lotus: {time: +new Date(2026, 10, 29, 5, 15), index: 0, section: 0, percent: 17}
        }));
    }""")
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    page.locator("[data-tab=history]").tap()
    expect(page.locator("#shelf")).not_to_contain_text("最近進度")
    expect(page.locator("#shelf .book-card")).to_have_count(0)
    expect(page.locator(".journal-entry")).to_have_count(0)
    expect(page.locator(".journal-book")).to_have_count(0)
    assert readings(page, "2026-12") == []
    assert readings(page, "2026-11") == [("2026-11-30", "medicine", None)]
    page.locator('[data-month="-1"]').tap()
    check_summary(page, "1天", "1次", "1部", "未知")
    expect(page.locator(".journal-entry")).to_contain_text("藥師")
    expect(page.locator(".journal-entry")).to_contain_text("05:15")
    for selector in (".journal-entry", ".journal-book", ".journal-daily .journal-heading"):
        expect(page.locator(selector)).to_contain_text("未知")
    expect(page.locator(".journal")).not_to_contain_text(re.compile(r"0\s*分鐘"))
    print("  previous month's bookmark counted once with unknown duration OK")
    page.locator("nav [data-tab=library]").tap()
    expect(page.locator('.hero [data-start="medicine"]')).to_contain_text("再次讀誦")

    open_book(page, "diamond")
    at(page, "2026-12-30T06:16")
    play = page.locator("#play")
    play.tap()
    expect(play).to_have_attribute("aria-pressed", "true")
    at(page, "2026-12-30T06:18")
    play.tap()
    expect(play).to_have_attribute("aria-pressed", "false")
    at(page, "2026-12-30T06:20")
    page.locator("#reader [data-action=settings]").tap()
    at(page, "2026-12-30T06:28")
    close_sheet(page, page.locator("#sheet header [data-action=close]").tap)
    at(page, "2026-12-30T06:30")
    assert readings(page, "2026-12") == []
    page.locator("#progress").fill("1000")
    at(page, "2026-12-30T06:33")
    back(page)
    assert readings(page, "2026-12") == [("2026-12-30", "diamond", 7)]

    at(page, "2026-12-30T20:00")
    open_book(page, "diamond")
    at(page, "2026-12-30T20:02")
    # Both lifecycle notifications may fire when the reader leaves the foreground.
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', {value: true, configurable: true});
        Object.defineProperty(document, 'visibilityState', {value: 'hidden', configurable: true});
        document.dispatchEvent(new Event('visibilitychange'));
        window.dispatchEvent(new Event('pagehide'));
    }""")
    at(page, "2026-12-30T20:06")
    page.evaluate("""() => {
        delete document.hidden;
        delete document.visibilityState;
        window.dispatchEvent(new Event('pageshow'));
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    at(page, "2026-12-30T20:07")
    page.locator("#progress").fill("1000")
    back(page)
    at(page, "2026-12-30T21:10")
    open_book(page, "amitabha")
    at(page, "2026-12-30T21:15")
    page.locator("#progress").fill("1000")
    back(page)

    at(page, "2026-12-31T23:57")
    open_book(page, "lotus")
    at(page, "2026-12-31T23:59")
    page.locator("#progress").fill("600")
    back(page)
    page.reload()
    at(page, "2027-01-01T00:01")
    open_book(page, "lotus")
    at(page, "2027-01-01T00:02")
    page.locator("#progress").fill("1000")
    back(page)
    page.reload()
    assert readings(page, "2026-12") == [
        ("2026-12-30", "diamond", 7), ("2026-12-30", "diamond", 3),
        ("2026-12-30", "amitabha", 5),
    ]
    assert readings(page, "2027-01") == [("2027-01-01", "lotus", 3)]
    assert readings(page, "2026-11") == [("2026-11-30", "medicine", None)]
    assert page.evaluate("JSON.parse(localStorage.getItem('sutra.history')).medicine.percent") == 100
    print("  offline reload, legacy progress, manual reading, playback, settings and background OK")

    page.locator("[data-tab=history]").tap()
    entries = page.locator(".journal-entry")
    books = page.locator(".journal-book")
    expect(entries).to_have_count(1)
    expect(entries).to_contain_text("普門品")
    expect(books).to_have_count(1)
    expect(entries).to_contain_text("2026/12/31 23:57")
    expect(entries).to_contain_text("00:02")
    page.locator('[data-month="-1"]').tap()
    page.locator('[data-day="2026-12-31"]').tap()
    expect(entries).to_have_count(0)
    page.locator('[data-day="2026-12-30"]').tap()
    expect(entries).to_have_count(3)
    expect(entries.filter(has_text="金剛")).to_have_count(2)
    expect(entries.filter(has_text="阿彌陀")).to_contain_text("21:10")
    morning = entries.filter(has_text="06:15")
    expect(morning).to_contain_text("金剛")
    expect(morning).to_contain_text("06:30")
    expect(books).to_have_count(2)
    expect(books.filter(has_text="金剛")).to_contain_text(re.compile(r"2\s*次"))
    check_summary(page, "1天", "3次", "2部", "15分鐘")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "journal overflow"
    page.locator('[data-day="2026-12-29"]').tap()
    expect(entries).to_have_count(0)
    expect(books).to_have_count(2)
    page.locator('[data-month="1"]').tap()
    expect(books).to_have_count(1)
    page.locator('[data-month="-1"]').tap()
    page.locator("[data-today]").tap()
    expect(entries).to_have_count(1)
    expect(entries).to_contain_text("00:02")
    print("  local midnight, year change, daily times, monthly overview and per-book totals OK")

    page.locator("nav [data-tab=library]").tap()
    at(page, "2027-01-01T09:00")
    page.locator('.book-card [data-open="fahua"]').tap()
    expect(page.locator("#chapter-name")).to_contain_text("卷第一")
    at(page, "2027-01-01T09:30")
    page.locator("#chapter-name").tap()
    close_sheet(page, lambda: page.locator("#volume-select").select_option(index=1))
    expect(page.locator("#chapter-name")).to_contain_text("卷第二")
    page.locator("#progress").fill("1000")
    assert readings(page, "2027-01") == [("2027-01-01", "lotus", 3)]
    page.locator("#chapter-name").tap()
    close_sheet(page, lambda: page.locator("#volume-select").select_option(index=6))
    at(page, "2027-01-01T10:00")
    page.locator("#progress").fill("1000")
    back(page)
    assert readings(page, "2027-01") == [
        ("2027-01-01", "lotus", 3), ("2027-01-01", "fahua", 60),
    ]
    page.locator("[data-tab=history]").tap()
    expect(entries).to_have_count(2)
    expect(entries.filter(has_text="妙法蓮華經")).to_contain_text("卷第一、卷第二、卷第七")
    check_summary(page, "1小時3分")
    print("  one session across volumes and hour formatting OK")

    page.locator("nav [data-tab=library]").tap()
    page.set_viewport_size({"width": 600, "height": 1400})
    page.locator("[data-action=add]").tap()
    title = "自訂 <b>經名</b> & 測試"
    page.locator("#editor input[type=text]").fill(title)
    page.locator("#editor textarea").fill("南無阿彌陀佛")
    page.locator("#editor [type=submit]").tap()
    page.locator('.book-card [data-open^="local-"]').tap()
    page.locator("#sutra").wait_for()
    at(page, "2027-01-01T10:04")
    expect(page.locator("#end [data-anchor]")).to_have_text("讀誦完畢")
    assert len(readings(page, "2027-01")) == 2
    page.locator("#end [data-anchor]").tap()
    page.locator("#end [data-anchor]").tap()
    expect(page.locator("#percent")).to_have_text("100%")
    back(page)
    page.locator("[data-edit]").tap()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#editor .remove").tap()
    page.reload()
    page.locator("[data-tab=history]").tap()
    expect(entries).to_have_count(3)
    expect(entries.filter(has_text=title)).to_contain_text("10:04")
    expect(books.filter(has_text=title)).to_contain_text(re.compile(r"4\s*分鐘"))
    expect(page.locator(".journal-entry b")).to_have_count(0)
    print("  custom titles, deleted book history and offline persistence OK")


def check_legacy(page):
    install(page)
    at(page, "2027-02-03T08:00")
    # A 1.4.0 installation can have timed sessions and older bookmarks together.
    page.evaluate("""() => {
        const start = +new Date(2027, 1, 3, 6, 15);
        const mark = {index: 0, section: 0, percent: 100};
        localStorage.setItem('sutra.history', JSON.stringify({
            diamond: {...mark, time: start + 10 * 60000},
            amitabha: {...mark, time: start + 20 * 60000},
            medicine: {...mark, time: +new Date(2027, 0, 31, 23, 35)}
        }));
        localStorage.setItem('sutra.journal.2027-02', JSON.stringify([{
            id: 'timed', book: 'diamond', day: '2027-02-03', title: '金剛般若波羅蜜經',
            start, end: start + 7 * 60000, startClock: '06:15:00', endClock: '06:22:00',
            volume: '', ms: 7 * 60000
        }]));
        const earlier = +new Date(2027, 0, 30, 8, 0);
        localStorage.setItem('sutra.journal.2027-01', JSON.stringify([{
            id: 'earlier', book: 'medicine', day: '2027-01-30', title: '藥師琉璃光如來本願功德經',
            start: earlier, end: earlier + 60000, startClock: '08:00:00', endClock: '08:01:00',
            volume: '', ms: 60000
        }]));
    }""")
    february = [("2027-02-03", "diamond", 7), ("2027-02-03", "amitabha", None)]
    for _ in range(2):
        page.reload()
        assert readings(page, "2027-01") == [("2027-01-30", "medicine", 1), ("2027-01-31", "medicine", None)]
        assert readings(page, "2027-02") == february
    page.locator("nav [data-tab=history]").tap()
    check_summary(page, "1天", "2次", "2部", "已知時長", "7分鐘")
    entries = page.locator(".journal-entry")
    expect(entries).to_have_count(2)
    expect(entries.filter(has_text="金剛")).to_contain_text("06:22")
    expect(entries.filter(has_text="阿彌陀")).to_contain_text("未知")
    expect(page.locator(".journal-daily .journal-heading")).to_contain_text(re.compile(r"7\s*分鐘"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "mixed journal overflow"

    # A fresh reading replaces the latest bookmark but must not replace the imported entry.
    page.locator("nav [data-tab=library]").tap()
    open_book(page, "amitabha")
    at(page, "2027-02-03T08:05")
    page.locator("#progress").fill("1000")
    back(page)
    page.reload()
    assert readings(page, "2027-02") == february + [("2027-02-03", "amitabha", 5)]
    page.locator("nav [data-tab=history]").tap()
    check_summary(page, "1天", "3次", "2部", "12分鐘")
    expect(page.locator("#shelf .book-card")).to_have_count(0)
    expect(entries.filter(has_text="06:35")).to_contain_text("未知")
    expect(entries.filter(has_text="08:00")).to_contain_text("08:05")
    book = page.locator(".journal-book").filter(has_text="阿彌陀")
    expect(book).to_contain_text(re.compile(r"2\s*次"))
    expect(book).to_contain_text(re.compile(r"5\s*分鐘"))
    print("  same-day deduplication, offline reloads, mixed durations and rereads OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_journal)
        run(name, check_legacy)
