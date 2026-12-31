"""Verify native swipe origins during playback in the offline phone reader."""

import argparse

from playwright.sync_api import expect

from check_reader import install, open_book, paused_position, run
from check_vertical import change_direction


# The browser may lock the gesture origin before delivering ANY touch event.
# In particular, do not take the first measurement after pointerdown.
SWIPE = r"""(view, sign) => {
    const text = view.querySelector('#sutra'), play = document.querySelector('#play');
    const bounds = view.getBoundingClientRect();
    const vertical = getComputedStyle(view).writingMode === 'vertical-rl';
    const extent = vertical ? bounds.width : bounds.height;
    const visible = () => {
        const r = text.getBoundingClientRect();
        return vertical ? r.right - bounds.right : bounds.top - r.top;
    };
    const native = () => vertical ? -view.scrollLeft : view.scrollTop;
    const send = (type, delta = 0) => view.dispatchEvent(new PointerEvent(type, {
        pointerType:'touch', pointerId:17, isPrimary:true, button:0, bubbles:true,
        clientX:bounds.left + bounds.width * .25 + (vertical ? delta : 0),
        clientY:bounds.top + bounds.height * .5 - (vertical ? 0 : delta)
    }));
    const raf = window.requestAnimationFrame, cancel = window.cancelAnimationFrame;
    const queue = new Map();
    let id = 0, time = performance.now();
    function tick() {
        const callbacks = [...queue.values()];
        queue.clear();
        if (!callbacks.length) throw Error('Playback ended unexpectedly');
        time += 1000 / 30;
        for (const fn of callbacks) fn(time);
    }
    try {
        window.requestAnimationFrame = fn => { queue.set(++id, fn); return id; };
        window.cancelAnimationFrame = key => queue.delete(key);
        const start = visible();
        play.click();
        for (let i = 0; i < 3000 && visible() < start + 3 * extent; i += 20) {
            for (let n = 0; n < 20; n++) tick();
        }
        const before = visible();
        if (before - start < 3 * extent) throw Error('Did not travel three screens');
        const origin = native();
        send('pointerdown');
        for (let i = 0; i < 4; i++) tick();
        const held = visible();
        if (origin !== native()) throw Error('Touch changed the native swipe origin');
        const target = origin + sign * 96;
        if (sign > 0) send('pointermove', 20);
        else send('pointercancel');
        if (vertical) view.scrollLeft = -target;
        else view.scrollTop = target;
        if (sign > 0) send('pointercancel');
        return {before, origin, held, target, after:visible()};
    } finally {
        window.requestAnimationFrame = raf;
        window.cancelAnimationFrame = cancel;
    }
}"""


def check_swipe(page):
    page.set_viewport_size({"width": 390, "height": 844})
    install(page)
    page.reload()
    open_book(page, "diamond")
    page.locator("#toggle-zhuyin").tap()
    page.locator("#speed").fill("40")
    view = page.locator("#viewport")
    for direction in ("horizontal", "vertical"):
        if direction == "vertical":
            change_direction(page, direction)
        for focus in (False, True):
            page.locator("#progress").fill("250" if focus else "0")
            if focus:
                page.locator(".controls [data-action=focus]").tap()
                expect(page.locator("#leave-focus")).to_be_visible()
            for sign in (-1, 1):
                m = view.evaluate(SWIPE, sign)
                assert abs(m["origin"] - m["before"]) <= .51, m
                assert abs(m["held"] - m["before"]) <= .05, m
                assert abs(m["after"] - m["target"]) <= .51, m
                expect(page.locator("#play")).to_have_attribute("aria-pressed", "false")
                expect(page.locator("#speed")).to_have_value("40")
                assert abs(paused_position(page) - m["target"]) <= .51, m
                # Model decreasing native momentum after the touch ends,
                # then resume without allowing the old position to reappear.
                final = view.evaluate("""async (v, sign) => {
                    const rtl = getComputedStyle(v).writingMode === 'vertical-rl';
                    const native = () => rtl ? -v.scrollLeft : v.scrollTop;
                    let y = native();
                    for (const delta of [18, 13, 9, 5, 3]) {
                        y += sign * delta;
                        if (rtl) v.scrollLeft = -y;
                        else v.scrollTop = y;
                        await new Promise(requestAnimationFrame);
                        if (Math.abs(native() - y) > .51) throw Error('Momentum was overwritten');
                    }
                    return y;
                }""", sign)
                assert abs(final - m["target"] - sign * 48) <= .51, m
                box = view.bounding_box()
                center = (box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
                page.touchscreen.tap(*center)
                page.wait_for_function("y => viewer.scrollTop - viewer.scrollLeft > y + 2", arg=final)
                page.touchscreen.tap(*center)
                assert final < paused_position(page) < final + 150, m
            if focus:
                page.locator("#leave-focus").tap()
            print(f"  {direction}, focus={focus}: contact, hold and both swipe directions OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_swipe)
