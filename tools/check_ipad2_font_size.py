"""Resize annotated vertical text offline and check the actual reading column."""
import argparse

from check_ipad2 import LANDSCAPE, PORTRAIT, install, ready
from check_ipad2_rotation import lines, turn
from check_reader import run


def open_book(page):
    ready(page)
    page.locator("[data-id=diamond]").tap()
    page.locator("#stage .lr-cell").first.wait_for()
    page.evaluate(r"""async () => {
        await document.fonts.ready;
        const rows = await (await fetch('data/diamond-1.json')).json();
        const {syllables} = await (await fetch('data/index.json')).json();
        window.reference = '';
        window.readings = [];
        for (const [text, codes] of rows) {
            let i = 0;
            for (const ch of text) {
                if (/\p{Unified_Ideograph}/u.test(ch)) {
                    readings[reference.length] = syllables[parseInt(codes.slice(i, i+2), 36)];
                    i += 2;
                }
                window.reference += ch;
            }
            if (i !== codes.length) throw Error('Invalid source readings');
        }
    }""")


def resize(page, size):
    page.locator("#reading .gear").tap()
    assert page.locator("#phonetic").is_checked()
    page.locator("#size").fill(str(size))
    page.locator("[data-action=close]").tap()


def check_notes(page, size, first=None):
    # Check the generated syllable and tone against the offline source. For
    # the rightmost column, also check clipping by the reading viewport.
    page.locator("#stage .lr-vertical.lr-notes").evaluate(r"""(sheet, [size, first]) => {
        const view = sheet.parentElement.getBoundingClientRect();
        let offset = reference.indexOf(sheet.textContent), checked = 0;
        if (getComputedStyle(sheet.querySelector('.lr-p')).fontSize !== size + 'px')
            throw Error('Font size was not applied');
        for (const cell of sheet.querySelectorAll('.lr-cell')) {
            const at = offset;
            offset += cell.textContent.length;
            const sound = readings[at];
            if (!sound) continue;
            const box = cell.getBoundingClientRect();
            if (box.right <= view.left || box.left >= view.right) continue;
            const note = getComputedStyle(cell, '::before');
            const tone = getComputedStyle(cell, '::after');
            const letters = note.content.replace(/\\a\s?|["\n]/gi, '');
            if (!letters || letters + (cell.dataset.tone || '') !== sound)
                throw Error('Wrong or missing reading at ' + at);
            const marks = cell.dataset.tone ? [note, tone] : [note];
            for (const mark of marks) {
                if (mark.content === 'none' || mark.display === 'none' || mark.visibility !== 'visible' ||
                    !(parseFloat(mark.height) > 0 && parseFloat(mark.width) > 0))
                    throw Error('Missing syllable or tone at ' + at);
                const right = box.left + parseFloat(mark.left) + parseFloat(mark.width);
                if (first && at >= first.start && at <= first.stop && right > view.right + .1)
                    throw Error('Clipped leading annotation at ' + at + ' size ' + size);
            }
            checked++;
        }
        if (!checked) throw Error('No annotated text');
    }""", [size, first])


def check_sizes(page):
    page.set_viewport_size(PORTRAIT)
    page.goto(install(page))  # The server has stopped.
    open_book(page)
    page.locator("#reading .gear").tap()
    page.locator("#phonetic").check()
    page.locator("[data-action=vertical]").tap()
    page.locator("[data-action=close]").tap()
    for viewport in (PORTRAIT, LANDSCAPE):
        turn(page, viewport)
        # These offsets put a column near the right edge at its initial size.
        edge = 356 if viewport == PORTRAIT else 405
        for progress, sizes in [(362, (32, 48, 18, 32)), (354, (18, 48, 18)),
                                (361, (48, 18, 48)), (edge, (18, 48, 29, 18))]:
            resize(page, sizes[0])
            page.locator("#progress").fill(str(progress))
            offset = page.evaluate("LiteReader.position()")
            target = lines(page)[0]["start"]
            for size in sizes[1:]:
                resize(page, size)
                assert page.evaluate("LiteReader.position()") == offset, (viewport, progress, size)
                first = lines(page)[0]
                assert first["start"] <= target <= first["stop"], (viewport, progress, size, target, first)
                if size == sizes[0]:
                    assert first["start"] == target, ("Drift on return", progress, target, first)
                check_notes(page, size, first)
                if progress == edge and size == 48:
                    page.locator("[data-action=home]").tap()
                    page.reload()
                    open_book(page)
                    assert page.evaluate("LiteReader.position()") == offset
                    assert lines(page)[0]["start"] == first["start"]
                    check_notes(page, size, first)
        page.locator("#speed").fill("40")
        offset = page.evaluate("LiteReader.position()")
        page.locator("#play").tap()
        page.wait_for_function("p => LiteReader.position() > p + 5", arg=offset, timeout=4500)
        page.locator("#play").tap()
        check_notes(page, 18)
        # Enlarging the final page can make it longer than the viewport.
        # At 100% the last character must remain visible, even in that case.
        page.locator("#progress").fill("1000")
        final = lines(page)
        for size in (48, 18):
            resize(page, size)
            after = lines(page)
            assert after[-1]["stop"] == final[-1]["stop"], (viewport, size, after[-1])
            assert page.locator("#percent").text_content() == "100%"
            check_notes(page, size, after[0])
        assert after[0]["start"] == final[0]["start"]
        print(" ", viewport, "vertical resize, annotations, offline resume and playback OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_sizes)
