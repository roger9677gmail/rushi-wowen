"""Offline end-of-scripture tests. Run python tools/check_completion.py --browser both."""

import argparse

from playwright.sync_api import expect

from check_reader import expect_progress, install, open_book, run
from check_vertical import change_direction
from check_volumes import back, wait_reader


def completed(page, *books):
    # Check every month, including any accidental backfill after restarting.
    rows = page.evaluate(r"""() => Object.keys(localStorage)
        .filter(key => /^sutra\.journal\.\d{4}-\d{2}$/.test(key)).sort()
        .flatMap(key => JSON.parse(localStorage.getItem(key)))""")
    assert [item["book"] for item in rows] == list(books), rows
    assert all(item.get("completed") is True for item in rows), rows
    assert len({item["id"] for item in rows}) == len(rows), rows


def scroll_to_end(page, vertical=False):
    # Use the native scroll event, independent of the player's range input.
    page.locator("#viewport").evaluate("""(view, vertical) => {
        if (vertical) view.scrollLeft = -view.scrollWidth;
        else view.scrollTop = view.scrollHeight;
    }""", vertical)
    expect(page.locator("#percent")).to_have_text("100%")


def play_last_lines(page):
    page.locator("#speed").fill("40")
    page.locator("#progress").fill("999")
    expect(page.locator("#percent")).to_have_text("99%")
    page.locator("#play").tap()
    expect(page.locator("#percent")).to_have_text("100%", timeout=20000)
    expect(page.locator("#play")).to_have_attribute("aria-pressed", "false")


def check_completion(page):
    page.set_viewport_size({"width": 390, "height": 844})
    install(page)
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    rail = page.locator("#progress")
    open_book(page, "diamond")
    back(page)
    completed(page)
    page.reload()
    completed(page)
    open_book(page, "diamond")
    rail.fill("630")
    back(page)
    page.reload()
    completed(page)
    page.locator("nav [data-tab=history]").tap()
    expect(page.locator(".journal-entry, .journal-book")).to_have_count(0)
    page.locator("nav [data-tab=library]").tap()
    open_book(page, "diamond")
    expect_progress(page, .63)
    rail.fill("990")
    completed(page)
    scroll_to_end(page)
    completed(page, "diamond")

    for _ in range(2):
        rail.fill("990")
        rail.fill("1000")
    page.locator("#reader [data-action=settings]").tap()
    page.locator("[data-key=font][data-value=sans]").tap()
    page.locator("#size").fill("32")
    page.locator("#sheet header [data-action=close]").tap()
    expect(page.locator("#percent")).to_have_text("100%")
    completed(page, "diamond")
    page.locator('#end [data-anchor="0"]').tap()
    expect(page.locator("#percent")).to_have_text("0%")
    change_direction(page, "vertical")
    expect(page.locator("#viewport")).to_have_css("writing-mode", "vertical-rl")
    completed(page, "diamond")
    scroll_to_end(page, vertical=True)
    completed(page, "diamond", "diamond")
    back(page)
    page.reload()
    completed(page, "diamond", "diamond")
    print("  preview, offline resume, manual scrolling, end deduplication and rereading OK")

    page.locator(".book-card [data-open=amitabha]").tap()
    expect(page.locator("#viewport")).to_have_css("writing-mode", "vertical-rl")
    play_last_lines(page)
    completed(page, "diamond", "diamond", "amitabha")
    change_direction(page, "horizontal")
    back(page)
    open_book(page, "lotus")
    play_last_lines(page)
    back(page)
    done = ("diamond", "diamond", "amitabha", "lotus")
    completed(page, *done)
    print("  4x automatic completion in both writing directions OK")

    page.locator(".book-card [data-open=golden]").tap()
    wait_reader(page, "golden")
    chapter = page.locator("#chapter-name")
    expect(chapter).to_contain_text("卷第一")
    rail.fill("1000")
    expect(page.locator("#percent")).to_have_text("100%")
    completed(page, *done)
    page.locator("#end [data-part-link]").tap()
    expect(chapter).to_contain_text("卷第二")
    rail.fill("999")
    page.locator("#play").tap()
    expect(chapter).to_contain_text("卷第三", timeout=20000)
    page.locator("#play").tap()
    completed(page, *done)
    chapter.tap()
    page.locator("#volume-select").select_option(index=3)
    expect(chapter).to_contain_text("卷第四")
    rail.fill("990")
    completed(page, *done)
    rail.fill("1000")
    completed(page, *done, "golden")
    back(page)
    page.reload()
    completed(page, *done, "golden")
    print("  intermediate volumes skipped, final volume counted once OK")

    # Finishing one scripture can open the next one automatically. The second
    # must stay out of the journal until it has been finished independently.
    page.locator("#home [data-action=settings]").tap()
    page.locator("[data-check=continuous]").check()
    page.locator("#sheet header [data-action=close]").tap()
    open_book(page, "diamond")
    rail.fill("999")
    page.locator("#play").tap()
    expect(page.locator(".reading-title")).to_contain_text("藥師", timeout=20000)
    back(page)
    page.reload()
    completed(page, *done, "golden", "diamond")
    print("  continuous reading counts the finished scripture only OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_completion)
