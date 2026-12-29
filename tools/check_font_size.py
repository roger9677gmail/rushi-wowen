"""Check annotated font changes in the offline phone reader in both directions."""
import argparse

from playwright.sync_api import expect

from check_reader import install, run
from check_rotation import LANDSCAPE, PORTRAIT, lines, turn
from check_vertical import change_direction


def resize(page, size):
    page.locator("#reader [data-action=settings]").tap()
    assert page.locator("[data-check=zhuyin]").is_checked()
    page.locator("#size").fill(str(size))
    page.locator("#sheet header [data-action=close]").tap()
    expect(page.locator("#sutra")).to_have_css("font-size", f"{size}px")


def check_notes(page, first=None):
    # Match the leading glyph centers from check_rotation independently of
    # the saved bookmark. At 100%, require the final annotated cell instead.
    page.locator("#viewport").evaluate("""(view, first) => {
        const screen = view.getBoundingClientRect(), range = document.createRange();
        const vertical = getComputedStyle(view).writingMode === 'vertical-rl';
        const last = first === null && [...view.querySelectorAll('[data-part] .han')].at(-1);
        const clipped = (top, left, bottom, right) => top < screen.top - .1 || left < screen.left - .1 ||
            bottom > screen.bottom + .1 || right > screen.right + .1;
        let checked = 0;
        for (const part of view.querySelectorAll('[data-part]')) {
            const rect = part.getBoundingClientRect();
            if (rect.bottom <= screen.top || rect.top >= screen.bottom ||
                rect.right <= screen.left || rect.left >= screen.right) continue;
            for (const cell of part.querySelectorAll('.han')) {
                range.selectNodeContents(cell);
                const glyph = range.getBoundingClientRect();
                const edge = vertical ? screen.right - (glyph.left + glyph.right)/2
                                      : (glyph.top + glyph.bottom)/2 - screen.top;
                if (edge < 0 || edge >= (vertical ? screen.width : screen.height)) continue;
                const box = cell.getBoundingClientRect();
                const note = getComputedStyle(cell, '::before');
                if (!cell.dataset.zy || !note.content.includes(cell.dataset.zy))
                    throw Error('Missing reading for ' + cell.textContent);
                const required = first === null ? cell === last : Math.abs(edge - first) <= 8;
                const marks = cell.dataset.tone ? [note, getComputedStyle(cell, '::after')] : [note];
                for (const m of marks) {
                    if (m.content === 'none' || m.visibility !== 'visible' ||
                        !(parseFloat(m.height) > 0 && parseFloat(m.width) > 0))
                        throw Error('Missing annotation or tone for ' + cell.textContent);
                    const top = box.top + parseFloat(m.top) + parseFloat(m.marginTop);
                    const right = box.right - parseFloat(m.right);
                    if (required && clipped(top, right - parseFloat(m.width), top + parseFloat(m.height), right))
                        throw Error('Clipped annotation for ' + cell.textContent);
                }
                if (required) {
                    if (clipped(box.top, box.left, box.bottom, box.right))
                        throw Error('Clipped cell for ' + cell.textContent);
                    checked++;
                }
            }
        }
        if (!checked) throw Error(first === null ? 'Missing final character' : 'Missing leading line');
    }""", first["edge"] if first else None)


def check_layout(page, direction, viewport):
    turn(page, viewport)
    vertical = direction == "vertical"
    expect(page.locator("#viewport")).to_have_css("writing-mode", "vertical-rl" if vertical else "horizontal-tb")
    # These mid-volume offsets previously cut off syllables when enlarging
    # text or showed earlier lines when shrinking it. Near the end, the
    # scroll limit can move the original character below the first line.
    positions = (362, 359, 362) if vertical else (353, 367, 379)
    if viewport == LANDSCAPE:
        positions = (366, 357, 379) if vertical else (378, 374, 352)
    changes = [(18, 48, 26, 18), (26, 48, 26), (48, 18, 48)]
    for progress, sizes in [*zip(positions, changes), (998, (48, 18, 48))]:
        resize(page, sizes[0])
        page.locator("#progress").fill(str(progress))
        target = lines(page)[0]["start"]
        for size in sizes[1:]:
            resize(page, size)
            visible = lines(page)
            first = visible[0]
            last = visible[-1] if progress == 998 else first
            assert first["start"] <= target <= last["stop"], (direction, viewport, progress, size, target, first)
            if size == sizes[0]:
                assert first["start"] == target, ("Drift on return", progress, target, first)
            if progress != 998:
                check_notes(page, first)
            if sizes[0] == 18 and size == 48:
                page.reload()
                page.locator("#sutra .noted .han").first.wait_for()
                page.evaluate("document.fonts.ready")
                restored = lines(page)[0]
                assert restored["start"] == first["start"], ("Offline restart", first, restored)
                check_notes(page, restored)
    page.locator("#progress").fill("1000")
    for size in (18, 48):
        resize(page, size)
        expect(page.locator("#percent")).to_have_text("100%")
        expect(page.locator("#end")).to_be_in_viewport()
        check_notes(page)
    page.locator("#progress").fill("440")
    page.locator("#speed").fill("40")
    resize(page, 26)
    position = page.locator("#viewport").evaluate("v => v.scrollTop - v.scrollLeft")
    page.locator("#play").tap()
    page.wait_for_function("""old => {
        const v = document.querySelector('#viewport');
        return v.scrollTop - v.scrollLeft > old + 5;
    }""", arg=position, timeout=4500)
    page.locator("#play").tap()
    print(" ", direction, viewport, "font changes, annotation bounds, offline resume, end and playback OK", flush=True)


def check_direction_switch(page):
    # The top margin chosen when enlarging horizontal text is too narrow
    # for the pronunciation marks on the right of a vertical column.
    page.locator("#progress").fill("353")
    target = lines(page)[0]["start"]
    page.locator("#reader [data-action=settings]").tap()
    page.locator("#size").fill("48")
    page.locator("[data-key=direction][data-value=vertical]").tap()
    page.locator("#sheet header [data-action=close]").tap()
    expect(page.locator("#viewport")).to_have_css("writing-mode", "vertical-rl")
    first = lines(page)[0]
    assert first["start"] <= target <= first["stop"], ("Resized and switched direction", target, first)
    check_notes(page, first)


def check_sizes(page):
    page.set_viewport_size(PORTRAIT)
    install(page)
    page.reload()  # The local server has stopped.
    page.locator("[data-open=diamond]").first.tap()
    page.locator("#toggle-zhuyin").tap()
    page.locator("#sutra .noted .han").first.wait_for()
    page.evaluate("document.fonts.ready")
    check_direction_switch(page)
    for direction in ("horizontal", "vertical"):
        change_direction(page, direction)
        for viewport in (PORTRAIT, LANDSCAPE):
            check_layout(page, direction, viewport)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_sizes)
