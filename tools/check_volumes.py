"""Offline long-book tests. Run python tools/check_volumes.py --browser both."""

import argparse

from playwright.sync_api import expect

from check_reader import check_width, expect_progress, install, run, speed_sample


# Each search sample occurs late in its book. The final one includes an astral Han character.
BOOKS = {
    "fahua": ("妙法蓮華經", 7, "卷第七", "觀世音菩薩普門品第二十五",
              "為諸佛護念", "普賢菩薩勸發品第二十八", "受持佛語，作禮而去"),
    "huayan": ("大方廣佛華嚴經", 80, "卷第八十", "諸菩薩住處品第三十二",
               "遙伸右手", "入法界品第三十九之二十一", "慎勿於此懷疑念"),
    "golden": ("金光明經", 4, "卷第四", "捨身品第十七",
               "積聚成𧂐", "流水長者子品第十六", "踴躍歡喜作禮而去"),
}


def back(page):
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()


def wait_reader(page, book):
    page.locator("#reader").wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    assert page.url.endswith("#read/" + book)
    expect(page.locator("#sutra h1")).to_have_text(BOOKS[book][0])
    check_width(page)


def search(page, query):
    page.locator("#home [data-action=search]").tap()
    page.locator("#query").fill(query)


def check_volume(page, book):
    title, count, last, chapter, _, _, ending = BOOKS[book]
    card = page.locator(f'.book-card [data-open="{book}"]')
    expect(card).to_contain_text(f"{count} 卷")
    if book == "fahua":
        search(page, "法華經")
        result = page.locator('#results [data-open="fahua"]:not([data-section])')
        expect(result).to_contain_text(title)
        result.tap()
    else:
        card.tap()
    wait_reader(page, book)
    label = page.locator("#chapter-name")
    expect(label).to_contain_text("卷第一")
    expect(page.locator("#sutra p").first).to_contain_text("如是我聞")
    expect(page.locator("#sutra")).not_to_contain_text(ending)
    rail = page.locator("#progress")
    play = page.locator("#play")
    page.locator("#speed").fill("40")
    rail.fill("999")
    play.tap()
    expect(label).to_contain_text("卷第二", timeout=20000)
    expect(play).to_have_attribute("aria-pressed", "true")
    assert speed_sample(page, 600) > 1, f"{book} did not keep scrolling after turning the volume"
    play.tap()
    expect(play).to_have_attribute("aria-pressed", "false")

    # Exercise the picker, the previous/next controls and a link to a non-initial chapter.
    label.tap()
    picker = page.locator("#volume-select")
    expect(picker.locator("option")).to_have_count(count)
    picker.select_option(index=count - 1)
    expect(label).to_contain_text(last)
    expect(page.locator("#sutra p").last).to_contain_text(ending)
    expect_progress(page, 0)
    label.tap()
    buttons = page.locator(".volume-nav button")
    expect(buttons.last).to_be_disabled()
    buttons.first.tap()
    expect(label).not_to_contain_text(last)
    label.tap()
    buttons.last.tap()
    expect(label).to_contain_text(last)
    label.tap()
    page.locator("#panel .row-link[data-part-link]").filter(has_text=chapter).tap()
    expect(label).to_contain_text(chapter)
    assert int(rail.input_value()) > 0
    label.tap()
    expect(page.locator('#panel [aria-current="location"]')).to_contain_text(chapter)
    page.locator("#sheet header [data-action=close]").tap()

    # The progress slider measures this volume. The library tracks the whole book.
    rail.fill("410")
    expect_progress(page, .41)
    saved = label.text_content()
    back(page)
    page.reload()
    card.tap()
    wait_reader(page, book)
    expect(label).to_have_text(saved)
    expect_progress(page, .41)
    back(page)
    print(f"  {book}: {count} volumes, automatic continuation, contents and progress OK", flush=True)


def check_search_and_readings(page, book):
    _, _, last, _, phrase, chapter, _ = BOOKS[book]
    search(page, phrase)
    hit = page.locator(f'#results [data-open="{book}"][data-match]')
    expect(hit).to_have_count(1)
    expect(hit).to_contain_text(last)
    hit.tap()
    wait_reader(page, book)
    expect(page.locator("#chapter-name")).to_contain_text(chapter)
    mark = page.locator("#sutra mark")
    expect(mark).to_have_text(phrase)
    expect(mark).to_be_in_viewport()
    toggle = page.locator("#toggle-zhuyin")
    before = page.locator("#sutra").text_content()
    toggle.tap()
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(mark.locator("[data-zy]")).to_have_count(len(phrase))
    assert page.locator("#sutra").text_content() == before
    assert page.locator("#sutra").evaluate(r"""root => {
        const fields = Array.from(root.querySelectorAll('header, [data-part]'));
        return fields.every(el => {
            const chars = Array.from(el.textContent).filter(c => /\p{Unified_Ideograph}/u.test(c));
            const notes = Array.from(el.querySelectorAll('[data-zy]'));
            return notes.length === chars.length && notes.every((n, i) =>
                n.parentElement.textContent === chars[i] && /^[ㄅ-ㄩ]{1,3}[ˊˇˋ˙]?$/.test(n.dataset.zy + n.dataset.tone));
        });
    }"""), book
    toggle.tap()
    expect(mark).to_have_text(phrase)
    expect(page.locator("#sutra [data-zy]")).to_have_count(0)
    back(page)
    print(f"  {book}: offline search in {last}, annotation coverage and toggle OK", flush=True)


def check_volumes(page):
    page.set_viewport_size({"width": 390, "height": 844})
    install(page)
    # install() has stopped its server. Every reload now depends on the PWA cache.
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    for book in BOOKS:
        check_volume(page, book)
        check_search_and_readings(page, book)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_volumes)
