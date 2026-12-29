"""Reader gestures offline. Run python tools/check_tap_zones.py --browser both."""

import argparse

from playwright.sync_api import expect

from check_reader import install, open_book, run
from check_vertical import change_direction


def state(page, speed, playing):
    # The toolbar still holds the controls' state when focus mode hides it.
    expect(page.locator("#speed")).to_have_value(str(speed))
    expect(page.locator("#speed")).to_have_attribute("aria-valuetext", f"{speed / 10:.1f}×")
    expect(page.locator("#play")).to_have_attribute("aria-pressed", str(playing).lower())


def tap(page, fraction, speed, playing):
    box = page.locator("#viewport").bounding_box()
    page.touchscreen.tap(box["x"] + box["width"] * fraction, box["y"] + box["height"] * .45)
    state(page, speed, playing)


def distance(page):
    return page.locator("#viewport").evaluate("v => v.scrollTop + Math.abs(v.scrollLeft)")


def expect_movement(page):
    page.wait_for_function("""start => {
        const v = document.querySelector('#viewport');
        return v.scrollTop + Math.abs(v.scrollLeft) > start + 2;
    }""", arg=distance(page), timeout=5000)


def exercise_zones(page):
    # Probe just inside either side of the one-third and two-thirds boundaries.
    start = distance(page)
    tap(page, .30, 9, False)
    tap(page, .70, 10, False)
    assert distance(page) == start, "adjusting the speed moved a paused reader"
    tap(page, .38, 10, True)
    expect_movement(page)
    # A side tap must not stop and restart the player, even briefly.
    page.evaluate("""() => {
        window.playChanges = 0;
        window.playObserver = new MutationObserver(events => window.playChanges += events.length);
        window.playObserver.observe(document.querySelector('#play'),
            {attributes: true, attributeFilter: ['aria-pressed']});
    }""")
    tap(page, .88, 11, True)
    tap(page, .88, 12, True)
    tap(page, .12, 11, True)
    expect_movement(page)
    assert page.evaluate("() => { playObserver.disconnect(); return playChanges; }") == 0
    tap(page, .62, 11, False)
    tap(page, .12, 10, False)


def check_tap_zones(page):
    page.set_viewport_size({"width": 390, "height": 844})
    install(page)
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    open_book(page, "diamond")
    page.locator("#progress").fill("300")
    state(page, 10, False)
    for direction in ("horizontal", "vertical"):
        if direction == "vertical":
            change_direction(page, direction)
            page.locator("#toggle-zhuyin").tap()
            expect(page.locator("#viewport")).to_have_css("writing-mode", "vertical-rl")
        exercise_zones(page)
        page.locator(".controls [data-action=focus]").tap()
        expect(page.locator("#leave-focus")).to_be_visible()
        exercise_zones(page)
        page.set_viewport_size({"width": 844, "height": 390})
        page.wait_for_function("viewer.clientWidth > 600 && !sizeChanged() && !resizeFrame")
        tap(page, .12, 9, False)
        notice = page.locator("#notice")
        expect(notice).to_be_in_viewport()
        expect(notice).to_have_text("速度 0.9×")
        tap(page, .50, 9, True)
        tap(page, .88, 10, True)
        expect(notice).to_have_text("速度 1.0×")
        tap(page, .50, 10, False)
        expect(notice).to_have_text("已暫停")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_function("viewer.clientWidth < 500 && !sizeChanged() && !resizeFrame")
        page.locator("#leave-focus").tap()
        state(page, 10, False)
        print(f"  {direction}: both modes, uninterrupted speed adjustment, center toggle and landscape feedback OK")

    change_direction(page, "horizontal")
    page.locator("#speed").fill("2")
    tap(page, .12, 2, False)
    page.locator("#speed").fill("40")
    tap(page, .88, 40, False)
    tap(page, .12, 39, False)
    page.reload()
    page.locator("#reader").wait_for()
    state(page, 39, False)
    print("  0.2x and 4x limits, offline speed persistence OK")

    # A drag that ends near its starting point can still produce a click.
    # Use the empty left margin so selection cannot mask a false speed change.
    tap(page, .50, 39, True)
    expect_movement(page)
    box = page.locator("#viewport").bounding_box()
    x, y = box["x"] + 8, box["y"] + box["height"] * .5
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 65, steps=4)
    page.mouse.move(x, y, steps=4)
    page.mouse.up()
    state(page, 39, False)
    page.locator("#progress").fill("1000")
    page.locator('#end [data-anchor="0"]').tap()
    expect(page.locator("#percent")).to_have_text("0%")
    state(page, 39, False)
    print("  drag pauses without adjusting speed, end button does not trigger a zone OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_tap_zones)
