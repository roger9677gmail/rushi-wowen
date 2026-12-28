"""Check fast scrolling and lazy annotation on a phone-sized offline reader."""
import argparse

from playwright.sync_api import expect

from check_reader import install, run


def check_notes(view):
    # Every on-screen annotation must be painted, including after long jumps.
    assert view.evaluate("""v => {
      const screen = v.getBoundingClientRect();
      const near = [...v.querySelectorAll('[data-part]')].filter(p => {
        const r = p.getBoundingClientRect();
        return r.top < screen.bottom && r.bottom > screen.top &&
               r.left < screen.right && r.right > screen.left;
      });
      return near.length > 0 && near.every(p => {
        const glyph = p.querySelector('.han');
        return !glyph || getComputedStyle(glyph, '::before').content.includes(glyph.dataset.zy);
      });
    }""")


def test_scroll(page):
    page.set_viewport_size({"width":390, "height":844})
    install(page)
    page.reload()
    assert page.evaluate("window.CANON_INDEX.length === 3 && !window.CANON && !window.CANON_ZY")
    page.locator('#home [data-action=settings]').tap()
    page.locator('[data-check=zhuyin]').check()
    page.locator('#sheet header [data-action=close]').tap()
    page.locator('[data-open=fahua]').first.tap()
    view = page.locator('#viewport')
    view.wait_for()
    expect(page.locator('#toggle-zhuyin')).to_have_attribute('aria-pressed', 'true')
    page.locator('#speed').fill('40')
    for vertical in (False, True):
        if vertical:
            page.locator('#reader [data-action=settings]').tap()
            page.locator('[data-value=vertical]').tap()
            page.locator('#sheet header [data-action=close]').tap()
        for jump in (750, 130, 450):
            page.locator('#progress').fill(str(jump))
            check_notes(view)
        result = view.evaluate("""async (v, vertical) => {
          const play = document.querySelector('#play');
          const position = () => vertical ? -v.scrollLeft : v.scrollTop;
          const start = position(), frames = [];
          let updates = 0, reversals = 0, prev = start;
          const observer = new MutationObserver(() => updates++);
          observer.observe(document.querySelector('#percent'), {childList:true, subtree:true});
          const text = document.querySelector('#sutra');
          play.click();
          const begin = performance.now();
          await new Promise((resolve, reject) => {
            function sample(t) {
              if (text.style.transform) return reject(new Error('Unexpected second scroll transform'));
              const at = position();
              if (at < prev) reversals++;
              prev = at;
              frames.push(t);
              if (t - begin < 3000) requestAnimationFrame(sample);
              else resolve();
            }
            requestAnimationFrame(sample);
          });
          play.click();
          observer.disconnect();
          const gaps = frames.slice(1).map((t,i) => t-frames[i]).sort((a,b)=>a-b);
          return {frames:frames.length, reversals, updates, moved:position()-start,
                  p95ms:gaps[Math.floor(gaps.length * .95)]};
        }""", vertical)
        print('  vertical' if vertical else '  horizontal', result, flush=True)
        assert result['moved'] > 40 and result['reversals'] == 0
        assert result['updates'] < 10, "percent label repainted repeatedly"
        check_notes(view)
        expect(page.locator('#play')).to_have_attribute('aria-pressed','false')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium","webkit","both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium","webkit"] if selected == "both" else [selected]):
        run(engine, test_scroll)
