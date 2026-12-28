"""Offline vertical reading and cross-volume tests. Run with --browser both."""
import argparse

from playwright.sync_api import expect

from check_reader import install, run


def change_direction(page, direction):
    page.locator("#reader [data-action=settings]").tap()
    page.locator(f'[data-key=direction][data-value={direction}]').tap()
    page.locator("#sheet header [data-action=close]").tap()


def check_vertical(page):
    page.set_viewport_size({"width": 390, "height": 844})
    install(page)
    page.reload()
    page.locator('[data-open="diamond"]').first.tap()
    view = page.locator("#viewport")
    root = page.locator("#sutra")
    chapter = page.locator("#chapter-name")
    change_direction(page, "vertical")
    expect(view).to_have_css("writing-mode", "vertical-rl")
    page.evaluate("document.fonts.ready.then(() => true)")
    assert view.evaluate("v => v.scrollWidth > 10000 && v.scrollLeft === 0 && v.scrollHeight <= v.clientHeight + 1")
    assert root.evaluate("""el => {
        const head = el.querySelector('h1').getBoundingClientRect();
        const section = el.querySelector('h2').getBoundingClientRect();
        const body = el.querySelector('p').getBoundingClientRect();
        return head.left > section.right && section.left > body.right;
    }""")
    page.locator("#toggle-zhuyin").tap()
    assert root.evaluate("""el => {
        const p = el.querySelector('p'), chars = p.querySelectorAll('.han');
        const a = chars[0].getBoundingClientRect(), b = chars[1].getBoundingClientRect();
        const note = getComputedStyle(chars[0], '::before');
        const left = a.right - parseFloat(note.width) - parseFloat(note.right);
        const punctuation = document.createRange();
        punctuation.selectNode(p.querySelector('.punct').lastChild);
        return Math.abs(a.x - b.x) < 1 && a.bottom <= b.top + 1 && left >= a.x + a.width * .5
            && note.content.includes(chars[0].dataset.zy)
            && punctuation.getBoundingClientRect().bottom <= chars[4].getBoundingClientRect().top + 1;
    }""")
    page.locator("#play").tap()
    page.wait_for_function("document.querySelector('#viewport').scrollLeft < -4")
    page.locator("#play").tap()
    pos = view.evaluate("el => el.scrollLeft")
    page.wait_for_timeout(200)
    assert view.evaluate("el => el.scrollLeft") == pos
    chapter.tap()
    page.locator("#panel [data-anchor]").filter(has_text="離色離相分第二十").tap()
    expect(chapter).to_contain_text("第二十")
    page.locator("#progress").fill("420")
    title = chapter.text_content()
    for direction in ("horizontal", "vertical"):
        change_direction(page, direction)
        expect(chapter).to_have_text(title)
    page.reload()
    expect(view).to_have_css("writing-mode", "vertical-rl")
    expect(chapter).to_have_text(title)
    assert abs(int(page.locator("#progress").input_value()) - 420) < 12
    for w,h in ((844,390), (320,568), (390,844)):
        page.set_viewport_size({"width":w, "height":h})
        page.wait_for_timeout(200)
        expect(chapter).to_have_text(title)
        assert view.evaluate("v => v.scrollWidth > v.clientWidth && v.scrollHeight <= v.clientHeight + 2")
    page.locator("#toggle-zhuyin").tap()
    page.locator("[data-action=back]").tap()
    page.locator("#home [data-action=search]").tap()
    page.locator("#query").fill("夢幻泡影")
    page.locator("#results [data-match]").first.tap()
    expect(root.locator("mark")).to_be_in_viewport()
    page.locator("[data-action=back]").tap()
    page.locator(".book-card [data-open=huayan]").tap()
    chapter.tap()
    page.locator("#volume-select").select_option(index=78)
    expect(chapter).to_contain_text("卷第七十九")
    page.locator("#speed").fill("40")
    page.locator("#progress").fill("999")
    page.locator("#play").tap()
    expect(chapter).to_contain_text("卷第八十", timeout=15000)
    expect(page.locator("#play")).to_have_attribute("aria-pressed", "true")
    page.locator("#play").tap()
    page.locator("#progress").fill("1000")
    expect(root.locator("#end")).to_be_in_viewport()
    print("  vertical-rl, Zhuyin, punctuation, scroll, orientation, offline resume, search and continuous volumes OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_vertical)
