"""Phone rotation must keep the same printed characters in view."""
import argparse

from check_reader import install, run
from check_vertical import change_direction

PORTRAIT = {"width": 390, "height": 844}
LANDSCAPE = {"width": 844, "height": 390}

# Independent of the reader's own saved offsets, part ratios or progress slider.
# A reading line is visible once at least half a glyph is on screen.
READ_LINES = r"""() => {
    const view = document.querySelector('#viewport');
    const bounds = view.getBoundingClientRect();
    const vertical = getComputedStyle(view).writingMode === 'vertical-rl';
    const rows = [];
    let base = 0;
    const span = document.createRange();
    for (const block of document.querySelectorAll('#sutra [data-part]')) {
        const box = block.getBoundingClientRect();
        if (vertical ? box.left >= bounds.right : box.bottom <= bounds.top) {
            base += block.textContent.length;
            continue;
        }
        if (vertical ? box.right <= bounds.left : box.top >= bounds.bottom) break;
        const it = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
        while (it.nextNode()) {
            const node = it.currentNode;
            for (const ch of node.data.matchAll(/\p{Script=Han}/gu)) {
                span.setStart(node, ch.index);
                span.setEnd(node, ch.index + ch[0].length);
                const r = span.getBoundingClientRect();
                const edge = vertical ? bounds.right - r.right + r.width / 2
                                      : r.top - bounds.top + r.height / 2;
                if (edge >= (vertical ? bounds.width : bounds.height)) return rows;
                if (edge < 0) continue;
                let row = rows[rows.length - 1];
                if (!row || Math.abs(row.edge - edge) > 8) {
                    row = {edge, start: base + ch.index, text: ''};
                    rows.push(row);
                }
                row.stop = base + ch.index;
                row.text += ch[0];
            }
            base += node.length;
        }
    }
    return rows;
}"""


def lines(page):
    rows = page.evaluate(READ_LINES)
    assert rows, "No readable character in view"
    return rows


def turn(page, size):
    page.set_viewport_size(size)
    # On WebKit a full annotated rewrap may take longer than a timeout
    # on a busy runner. Wait for actual paints, including resize observers.
    page.evaluate("""() => new Promise(resolve => requestAnimationFrame(() =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))))""")
    page.wait_for_timeout(100)
    return lines(page)


def round_trip(page, progress, repeat=1):
    page.locator("#progress").fill(str(progress))
    page.wait_for_timeout(200)
    original = lines(page)[0]
    target = original["start"]
    for _ in range(repeat):
        for size in (LANDSCAPE, PORTRAIT):
            visible = turn(page, size)
            assert visible[0]["start"] <= target <= visible[-1]["stop"], (
                "The first readable character disappeared", progress, size, original, visible[0])
            if size == PORTRAIT:
                assert visible[0]["start"] == target, (
                    "Repeated rotation drift", progress, original, visible[0])


def playing_turn(page):
    # A short interval at the lowest speed lets us distinguish reading from a jump.
    page.locator("#speed").fill("2")
    page.locator("#progress").fill("555")
    page.locator("#play").tap()
    page.wait_for_timeout(400)
    original = lines(page)
    for size in (LANDSCAPE, PORTRAIT):
        visible = turn(page, size)
        assert page.locator("#play").get_attribute("aria-pressed") == "true"
        assert visible[0]["start"] <= original[1]["start"] <= visible[-1]["stop"], (
            "Jump during auto-scroll", size, original[:2], visible[0])
    position = "v => v.scrollTop - v.scrollLeft"
    viewport = page.locator("#viewport")
    previous = viewport.evaluate(position)
    page.wait_for_timeout(700)
    assert viewport.evaluate(position) > previous, "Scrolling froze after rotation"
    page.locator("#play").tap()


def check_rotation(page):
    page.set_viewport_size(PORTRAIT)
    install(page)
    page.reload()
    page.locator("[data-open=diamond]").first.tap()
    page.locator("#sutra p").first.wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    round_trip(page, 320, repeat=2)
    round_trip(page, 990)
    page.locator("#toggle-zhuyin").tap()
    round_trip(page, 204)
    playing_turn(page)
    print("  horizontal text, Zhuyin, near end and active scrolling OK")
    change_direction(page, "vertical")
    round_trip(page, 320, repeat=2)
    round_trip(page, 780)  # On Chromium the first character straddles the right edge.
    round_trip(page, 930)
    playing_turn(page)
    page.locator("#toggle-zhuyin").tap()
    round_trip(page, 780)
    print("  vertical text, Zhuyin, repeated turns and active scrolling OK")
    page.locator("[data-action=back]").tap()
    page.locator(".book-card [data-open=huayan]").tap()
    page.locator("#chapter-name").tap()
    page.locator("#volume-select").select_option(index=79)
    page.locator("#chapter-name").filter(has_text="卷第八十").wait_for()
    round_trip(page, 980)
    assert "卷第八十" in page.locator("#chapter-name").text_content()
    print("  last volume of Huayan OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_rotation)
