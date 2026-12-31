"""Offline app sharing. Run python tools/check_share.py --browser both."""

import argparse

from playwright.sync_api import expect

from check_reader import install, open_book, run


APP_URL = "https://roger9677gmail.github.io/rushi-wowen/"


def check_share(page):
    # Stub both APIs before any app code runs, including on offline reload.
    page.add_init_script("""(() => {
        window.calls = {shared: [], copied: []};
        Object.defineProperties(navigator, {
            share: {writable: true, value: async data => {
                calls.shared.push(data);
                if (calls.cancel) throw new DOMException('Cancelled', 'AbortError');
            }},
            clipboard: {value: {writeText: async text => {
                if (calls.denied) throw new DOMException('Denied', 'NotAllowedError');
                calls.copied.push(text);
            }}}
        });
    })()""")
    install(page)
    page.reload()
    assert page.evaluate("!!navigator.serviceWorker.controller")
    home = page.locator("#home [data-action=share]")
    close = page.locator("#sheet header [data-action=close]")
    send = page.locator("#share-send")
    copy = page.locator("#share-copy")
    home.tap()
    qr = page.locator("#sheet #share-qr")
    expect(qr).to_be_visible()
    qr.evaluate("img => img.decode()")
    assert qr.evaluate("img => img.naturalWidth === img.naturalHeight && img.naturalWidth > 0")
    assert page.evaluate("calls.shared.length === 0 && calls.copied.length === 0")

    send.tap()
    invitation, = page.evaluate("calls.shared")
    assert set(invitation) == {"title", "text", "url"} and invitation["url"] == APP_URL
    assert "如是我聞" in invitation["title"] and invitation["text"]
    close.tap()
    open_book(page, "diamond")
    page.locator("#progress").fill("370")
    assert page.url.endswith("#read/diamond")
    page.locator("#reader [data-action=settings]").tap()
    page.locator("#panel [data-action=share]").tap()
    page.evaluate("calls.cancel = true")
    send.tap()
    expect(page.locator("#sheet")).to_be_visible()
    assert page.evaluate("calls.shared") == [invitation, invitation]
    assert page.evaluate("calls.copied") == []
    copy.tap()
    assert page.evaluate("calls.copied") == [APP_URL]
    expect(page.locator("#share-status")).to_contain_text("複製")
    close.tap()
    expect(page.locator("#progress")).to_have_value("370")
    print("  offline QR, identical home and reader invitations, cancellation and copy OK")

    page.locator("#reader [data-action=back]").tap()
    page.evaluate("() => { navigator.share = undefined; calls.denied = true; }")
    home.tap()
    expect(send).to_be_hidden()
    copy.tap()
    link = page.locator("#share-url")
    expect(link).to_be_visible()
    expect(link).to_have_value(APP_URL)
    assert link.evaluate("input => input.readOnly")
    assert page.evaluate("calls.copied") == [APP_URL]
    print("  manual copy available without native sharing or clipboard permission OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="chromium")
    selected = parser.parse_args().browser
    for name in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(name, check_share)
