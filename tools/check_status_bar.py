"""Check the PWA's status-bar background with a simulated iPhone top inset."""

import argparse

from playwright.sync_api import expect

from check_reader import install, open_book, run


def inset(page, px):
    # Desktop engines don't expose the iPhone notch, even in mobile emulation.
    page.evaluate("n => document.documentElement.style.setProperty('--safe-top', n + 'px')", px)


def check_bar(page, scheme, height=47):
    colors = {"night": "#000000", "paper": "#faf7f0", "white": "#ffffff"}
    state = page.evaluate("""() => {
        const bar = getComputedStyle(document.body, '::before');
        const ctx = document.createElement('canvas').getContext('2d');
        function color(value) {
            ctx.fillStyle = '#ff00ff';
            ctx.fillStyle = value;
            return ctx.fillStyle;
        }
        return {
            theme: color(document.querySelector('meta[name=theme-color]').content),
            apple: document.querySelector('meta[name=apple-mobile-web-app-status-bar-style]').content,
            appearance: document.querySelector('meta[name=color-scheme]').content,
            root: color(getComputedStyle(document.documentElement).backgroundColor),
            body: color(getComputedStyle(document.body).backgroundColor),
            paper: color(getComputedStyle(document.querySelector('#reader')).backgroundColor),
            background: color(bar.backgroundColor), position: bar.position,
            top: bar.top, height: bar.height, width: parseFloat(bar.width),
            screen: innerWidth, content: bar.content, pointer: bar.pointerEvents
        };
    }""")
    assert state["theme"] == colors[scheme], state
    assert state["apple"] == ("black" if scheme == "night" else "default"), state
    assert state["appearance"] == ("dark" if scheme == "night" else "light"), state
    assert state["root"] == state["body"] == colors[scheme], state
    assert state["paper"] == ("#1f211f" if scheme == "night" else colors[scheme]), state
    assert state["height"] == f"{height}px", state
    if height:
        assert state["content"] not in ("none", "normal"), state
        assert state["position"] == "fixed" and state["top"] == "0px", state
        assert state["pointer"] == "none" and abs(state["width"] - state["screen"]) < 1, state
        assert state["background"] == colors[scheme], state


def choose(page, scheme):
    page.locator(f"#sheet [data-key=scheme][data-value={scheme}]").tap()
    check_bar(page, scheme)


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
                document.querySelector('meta[name=apple-mobile-web-app-status-bar-style]').content,
                typeof window.FOUR
            ];
        }
    })""")
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    assert page.evaluate("window.startupBar") == ["night", "#000000", "black", "undefined"]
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
    page.locator("#reader [data-action=settings]").tap()
    for scheme in ("white", "night", "paper"):
        choose(page, scheme)
    page.locator("#sheet header [data-action=close]").tap()
    check_bar(page, "paper")
    print("  reader, focus, zero landscape inset and light color restoration OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_status_bar)
