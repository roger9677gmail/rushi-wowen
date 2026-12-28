"""Verify visible Han characters, not just the tablet player's saved progress."""
import argparse

from check_ipad2 import LANDSCAPE, PORTRAIT, install, ready
from check_reader import run


# Find the virtualized window (including the offscreen rows) in the source
# before looking at the visible glyphs. A Range excludes the annotation width.
READ_LINES = r"""() => {
    const stage = document.querySelector('#stage');
    const text = stage.querySelector('.lr-sheet').textContent;
    const base = window.reference.indexOf(text);
    if (base < 0 || base !== window.reference.lastIndexOf(text))
        throw Error('Cannot uniquely locate rendered text in source');
    const vertical = !!stage.querySelector('.lr-vertical');
    const view = stage.getBoundingClientRect(), rows = [];
    let offset = base;
    const range = document.createRange();
    for (const cell of stage.querySelectorAll('.lr-cell')) {
        const at = offset;
        offset += cell.textContent.length;
        if (!cell.classList.contains('lr-han')) continue;
        range.selectNodeContents(cell);
        const box = range.getBoundingClientRect();
        const x = (box.left + box.right) / 2, y = (box.top + box.bottom) / 2;
        if (x < view.left || x > view.right || y < view.top || y > view.bottom) continue;
        const edge = vertical ? view.right - x : y - view.top;
        let row = rows[rows.length - 1];
        if (!row || Math.abs(edge - row.edge) > 8) {
            row = {edge, start: at, text: ''};
            rows.push(row);
        }
        row.stop = at;
        row.text += cell.textContent;
    }
    return rows;
}"""


def lines(page):
    rows = page.evaluate(READ_LINES)
    assert rows, "No readable character in view"
    return rows


def turn(page, size):
    page.set_viewport_size(size)
    # Layout runs on the next frame, then checks the final iOS size at 250 ms.
    page.wait_for_timeout(300)
    page.evaluate("""() => new Promise(resolve => requestAnimationFrame(() =>
        requestAnimationFrame(() => resolve(true))))""")
    return lines(page)


def round_trip(page, progress, repeat=1, reopen=False):
    page.locator("#progress").fill(str(progress))
    original = lines(page)[0]
    target = original["start"]
    for _ in range(repeat):
        for size in (LANDSCAPE, PORTRAIT):
            after = turn(page, size)
            if reopen and size == LANDSCAPE:
                page.locator("[data-action=home]").tap()
                page.locator("[data-id=diamond]").tap()
                page.locator("#stage .lr-cell").first.wait_for()
                resumed = lines(page)
                assert resumed[0]["start"] == after[0]["start"], (
                    "Lost reading position after reopening", progress, after[0], resumed[0])
            assert after[0]["start"] <= target <= after[-1]["stop"], (
                "Original first character is no longer visible", progress, size, original, after[0])
            if size == PORTRAIT:
                assert after[0]["start"] == target, (
                    "First character changed on return", progress, original, after[0])


def finish_landscape(page):
    turn(page, LANDSCAPE)
    page.locator("#progress").fill("1000")
    final = lines(page)
    upright = turn(page, PORTRAIT)
    assert upright[0]["start"] <= final[0]["start"] <= upright[-1]["stop"]
    assert upright[-1]["stop"] == final[-1]["stop"]
    assert page.locator("#percent").text_content() == "100%"
    assert turn(page, LANDSCAPE)[0]["start"] == final[0]["start"]
    turn(page, PORTRAIT)


def playing_turn(page):
    page.locator("#speed").fill("2")
    page.locator("#progress").fill("481")
    play = page.locator("#play")
    play.tap()
    page.wait_for_timeout(400)
    original = lines(page)
    for size in (LANDSCAPE, PORTRAIT):
        after = turn(page, size)
        assert play.get_attribute("aria-pressed") == "true", "Playback stopped"
        # The leading row may have advanced, but the next must remain in view.
        assert after[0]["start"] <= original[1]["start"] <= after[-1]["stop"], (
            "Text skipped during playback", size, original[1], after[0])
    offset = page.evaluate("LiteReader.position()")
    page.wait_for_function("offset => LiteReader.position() > offset", arg=offset, timeout=4500)
    play.tap()


def check_rotation(page):
    page.set_viewport_size(PORTRAIT)
    url = install(page)
    page.goto(url)
    ready(page)
    page.locator("[data-id=diamond]").tap()
    page.locator("#stage .lr-title").first.wait_for()
    page.evaluate("""async () => {
        await document.fonts.ready;
        const rows = await (await fetch('data/diamond-1.json')).json();
        window.reference = rows.map(row => row[0]).join('');
    }""")
    round_trip(page, 716, repeat=2)
    round_trip(page, 951)
    finish_landscape(page)
    page.locator("#notes").tap()
    round_trip(page, 851, reopen=True)
    finish_landscape(page)
    playing_turn(page)
    print("  offline landscape and portrait, horizontal text, annotations and playback OK")

    page.locator("#reading .gear").tap()
    page.locator("[data-action=vertical]").tap()
    page.locator("[data-action=close]").tap()
    page.locator(".lr-vertical.lr-notes").wait_for()
    round_trip(page, 966, repeat=2, reopen=True)
    round_trip(page, 996)
    playing_turn(page)
    page.locator("#notes").tap()
    round_trip(page, 926)
    round_trip(page, 996)
    print("  vertical text, annotations, repeated rotations, near end and playback OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_rotation)
