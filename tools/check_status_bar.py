"""Check the PWA's status-bar background with a simulated iPhone top inset."""

import argparse

from playwright.sync_api import expect

from check_reader import expect_progress, install, open_book, run


def inset(page, px):
    # Desktop engines don't expose the iPhone notch, even in mobile emulation.
    page.evaluate("n => document.documentElement.style.setProperty('--safe-top', n + 'px')", px)


def check_bar(page, scheme, height=47):
    colors = {"night": "#000000", "paper": "#faf7f0", "white": "#ffffff"}
    state = page.evaluate("""() => {
        const selector = document.querySelector('#sheet').open
            ? '#sheet > .status-bar' : 'body > .status-bar';
        const edge = document.querySelector(selector);
        const bar = getComputedStyle(edge);
        const rect = edge.getBoundingClientRect();
        const ctx = document.createElement('canvas').getContext('2d');
        function color(value) {
            ctx.fillStyle = '#ff00ff';
            ctx.fillStyle = value;
            return ctx.fillStyle;
        }
        return {
            theme: color(document.querySelector('meta[name=theme-color]').content),
            forced: !!document.querySelector('meta[name=apple-mobile-web-app-status-bar-style]'),
            appearance: document.querySelector('meta[name=color-scheme]').content,
            root: color(getComputedStyle(document.documentElement).backgroundColor),
            body: color(getComputedStyle(document.body).backgroundColor),
            paper: color(getComputedStyle(document.querySelector('#reader')).backgroundColor),
            background: color(bar.backgroundColor), position: bar.position,
            top: rect.top, height: bar.height, width: rect.width, boxHeight: rect.height,
            screen: innerWidth, clip: bar.backgroundClip, pointer: bar.pointerEvents
        };
    }""")
    assert state["theme"] == colors[scheme], state
    assert not state["forced"], state
    assert state["appearance"] == ("dark" if scheme == "night" else "light"), state
    assert state["root"] == state["body"] == colors[scheme], state
    assert state["paper"] == ("#1f211f" if scheme == "night" else colors[scheme]), state
    assert state["height"] == f"{height}px", state
    assert state["boxHeight"] > 10 and state["clip"] == "content-box", state
    assert state["position"] == "fixed" and state["top"] == 0, state
    assert state["pointer"] == "none" and abs(state["width"] - state["screen"]) < 1, state
    assert state["background"] == colors[scheme], state


def choose(page, scheme, height=47):
    page.locator(f"#sheet [data-key=scheme][data-value={scheme}]").tap()
    check_bar(page, scheme, height)


def check_status_bar(page):
    portrait = {"width": 390, "height": 844}
    page.set_viewport_size(portrait)
    install(page)
    inset(page, 47)
    page.locator("#home [data-action=settings]").tap()
    choose(page, "night")
    page.locator("#sheet header [data-action=close]").tap()
    expect(page.locator(".site-header")).to_have_css("padding-top", "47px")
    page.evaluate("window.scrollTo(0, 400)")
    page.wait_for_function("window.scrollY > 100")
    check_bar(page, "night")
    # The saved palette must be ready even before app.js and the scripture data.
    page.add_init_script("""document.addEventListener('readystatechange', () => {
        if (document.readyState === 'interactive') {
            window.startupBar = [
                document.documentElement.dataset.scheme,
                document.querySelector('meta[name=theme-color]').content,
                !!document.querySelector('meta[name=apple-mobile-web-app-status-bar-style]'),
                typeof window.FOUR
            ];
        }
    })""")
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    assert page.evaluate("window.startupBar") == ["night", "#000000", False, "undefined"]
    inset(page, 47)
    check_bar(page, "night")
    print("  night mode on the shelf, scroll and offline relaunch OK")

    open_book(page, "diamond")
    expect(page.locator("#reader")).to_have_css("padding-top", "47px")
    page.locator("#progress").fill("400")
    check_bar(page, "night")
    page.locator(".controls [data-action=focus]").tap()
    expect(page.locator("#leave-focus")).to_be_visible()
    assert page.locator("#viewport").bounding_box()["y"] == 47
    check_bar(page, "night")
    page.set_viewport_size({"width": 844, "height": 390})
    inset(page, 0)
    expect(page.locator("#reader")).to_have_css("padding-top", "0px")
    assert page.locator("#viewport").bounding_box()["y"] == 0
    check_bar(page, "night", 0)
    page.set_viewport_size(portrait)
    inset(page, 47)
    check_bar(page, "night")
    page.locator("#leave-focus").tap()
    print("  reader, focus and zero landscape inset OK")

    # On some iPhones the status bar is entirely outside the page, so the
    # portrait inset is zero as well. Check the edge after closing the dialog.
    page.emulate_media(color_scheme="dark")
    for height in (47, 0):
        inset(page, height)
        for scheme in ("night", "white", "night", "paper", "night", "white"):
            page.locator("#reader [data-action=settings]").tap()
            choose(page, scheme, height)
            page.locator("#sheet header [data-action=close]").tap()
            check_bar(page, scheme, height)
            expect_progress(page, .4)
    page.reload()
    assert page.evaluate("window.startupBar") == ["white", "#ffffff", False, "undefined"]
    inset(page, 0)
    check_bar(page, "white", 0)
    expect_progress(page, .4)
    page.locator("[data-action=back]").tap()
    page.locator("#shelf").wait_for()
    check_bar(page, "white", 0)
    print("  night to white and paper, dark OS, closed dialog, restored position and offline white launch OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_status_bar)
