"""Check fractional motion, 4x playback and annotations in the offline reader.

These measurements cover layout and frame pacing, not physical iPhone paints.
"""
import argparse

from playwright.sync_api import expect

from check_reader import install, run


CADENCE = r"""(v, vertical) => {
    const play = document.querySelector('#play'), speed = document.querySelector('#speed');
    const bounds = v.getBoundingClientRect();
    const axis = r => vertical ? r.right - bounds.right : bounds.top - r.top;
    const glyph = Array.from(v.querySelectorAll('.noted .han')).find(g => {
        const d = -axis(g.getBoundingClientRect());
        const extent = vertical ? bounds.width : bounds.height;
        return d > extent * .5 && d < extent * .95;
    });
    const read = () => axis(glyph.getBoundingClientRect());
    const raf = window.requestAnimationFrame, cancel = window.cancelAnimationFrame;
    const queue = new Map();
    let id = 0;
    window.requestAnimationFrame = fn => { queue.set(++id, fn); return id; };
    window.cancelAnimationFrame = key => queue.delete(key);
    const step = t => {
        const callbacks = [...queue.values()];
        queue.clear();
        if (!callbacks.length) throw Error('No playback callback');
        callbacks.forEach(fn => fn(t));
    };
    const results = [];
    try {
        for (const [rate, hz] of [[10,60],[2,120],[10,30]]) {
            speed.value = rate;
            speed.dispatchEvent(new Event('input'));
            play.click();
            let t = performance.now();
            for (let i = 0; i < 40; i++) step(t += 1000 / hz);
            let prev = read();
            const steps = [];
            for (let i = 0; i < 60; i++) {
                step(t += 1000 / hz);
                const current = read();
                steps.push(current - prev);
                prev = current;
            }
            const mean = steps.reduce((a,b) => a+b, 0) / steps.length;
            const spread = Math.max(...steps) - Math.min(...steps);
            if (Math.min(...steps) <= 0 || spread > .04)
                throw Error('Uneven glyph movement at ' + hz + 'Hz: ' + steps.slice(0,12));
            play.click();
            if (Math.abs(read() - prev) > .55) throw Error('Pause changed position');
            results.push(mean * hz * 10 / rate);
        }
    } finally {
        window.requestAnimationFrame = raf;
        window.cancelAnimationFrame = cancel;
        speed.value = 40;
        speed.dispatchEvent(new Event('input'));
    }
    if (Math.max(...results) > Math.min(...results) * 1.02)
        throw Error('Speed changed with refresh rate: ' + results);
    return results.map(n => +n.toFixed(2));
}"""


SAMPLE = r"""async (v, vertical) => {
    const text = document.querySelector('#sutra'), play = document.querySelector('#play');
    const bounds = v.getBoundingClientRect();
    const extent = vertical ? bounds.width : bounds.height;
    const native = () => vertical ? -v.scrollLeft : v.scrollTop;
    const position = () => {
        const box = text.getBoundingClientRect();
        return vertical ? box.right - bounds.right : bounds.top - box.top;
    };
    const start = position();
    const axis = r => vertical ? bounds.right - r.right : r.top - bounds.top;
    const cross = r => vertical ? r.top : r.left;
    const size = r => vertical ? r.width : r.height;
    const annotated = g => g.dataset.zy && getComputedStyle(g,'::before').content.includes(g.dataset.zy);

    // Index a single Han character per line once. The animation loop needs
    // only two visible probes and a check when another line enters the view.
    const lines = [], parts = [];
    for (const p of text.querySelectorAll('[data-part]')) {
        const rect = p.getBoundingClientRect();
        if (axis(rect) + size(rect) <= 0) continue;
        if (axis(rect) > 6 * extent) break;
        parts.push({p, start:axis(rect), length:size(rect)});
        let last = -Infinity;
        for (const g of p.querySelectorAll('.han')) {
            const box = g.getBoundingClientRect(), at = axis(box);
            if (at + size(box) <= 0 || at - last < 1) continue;
            if (at > 6 * extent) break;
            last = at;
            lines.push({g, at, across:cross(box), end:at+size(box), lazy:!annotated(g)});
        }
    }
    const gaps = [], faults = {reversals:0, jumps:0, drift:0, missing:0, reflow:0};
    let prev = start, updates = 0, loaded = 0, maxStep = 0;
    const observer = new MutationObserver(() => updates++);
    observer.observe(document.querySelector('#percent'), {childList:true, subtree:true});
    let origin = native();
    function sample() {
        if (native() !== origin) throw Error('Native scrolling moved during fractional playback');
        const now = position(), delta = now - prev, moved = now - start;
        if (delta < 0) faults.reversals++;
        prev = now;
        maxStep = Math.max(maxStep, delta);
        const visible = lines.filter(l => l.end > moved && l.at < moved + extent);
        if (visible.length < 2) throw Error('Too few visible lines');
        for (const l of visible) {
            if (l.seen && l !== visible[0] && l !== visible.at(-1)) continue;
            const box = l.g.getBoundingClientRect();
            if (Math.abs(axis(box) + moved - l.at) > .1 || Math.abs(cross(box) - l.across) > .1)
                faults.drift++;
            if (!l.g.isConnected || !annotated(l.g)) faults.missing++;
            else if (!l.seen && l.lazy) loaded++;
            l.seen = true;
        }
        return delta;
    }
    function pause() {
        play.click();
        origin = native();
        if (Math.abs(position() - prev) > .55 || Math.abs(position() - origin) > .1)
            throw Error('Position did not transfer to native scrolling');
        prev = position();
    }

    // Measure real browser frames before advancing a longer distance.
    const raf = window.requestAnimationFrame, cancel = window.cancelAnimationFrame;
    const next = () => new Promise(resolve => raf.call(window, resolve));
    play.click();
    let last = await next(), begin = last;
    sample();
    while (last - begin < 3000) {
        const t = await next();
        sample();
        gaps.push(t-last);
        last = t;
    }
    pause();
    observer.disconnect();
    gaps.sort((a,b) => a-b);
    const moved = position() - start;

    // Use the reader's own playback loop to cross lazy annotation boundaries
    // and insert a 250 ms stall into an otherwise steady 60 Hz stream.
    const queue = new Map(), ticks = [];
    let id = 0, stallPx = 0;
    window.requestAnimationFrame = fn => { queue.set(++id, fn); return id; };
    window.cancelAnimationFrame = key => queue.delete(key);
    try {
        play.click();
        let clock = performance.now();
        for (let i = 0; i < 3000 && prev-start < 5*extent; i++) {
            const callbacks = [...queue.values()];
            queue.clear();
            if (!callbacks.length) throw Error('Playback stopped');
            const late = i % 31 === 30;
            clock += late ? 250 : 1000/60;
            for (const fn of callbacks) fn(clock);
            const delta = sample();
            if (late) stallPx = Math.max(stallPx, delta);
            else if (i) ticks.push(delta);
        }
        pause();
    } finally {
        window.requestAnimationFrame = raf;
        window.cancelAnimationFrame = cancel;
    }
    // Allow one pixel of rounding. A stall on a steady 60 Hz display should
    // advance by at most 1.5 normal frames, without catch-up on later ticks.
    const speed = ticks.reduce((a,b) => a+b, 0) * 60 / ticks.length;
    faults.jumps = ticks.filter(step => step > speed/60 + 1.1).length;
    if (stallPx > speed*1.5/60 + 1.1) faults.jumps++;
    await next();
    await next();
    if (position() !== prev) throw Error('Scrolling continued after pause');
    for (const part of parts) {
        const rect = part.p.getBoundingClientRect();
        if (Math.abs(axis(rect) + prev - start - part.start) > .1 ||
            Math.abs(size(rect) - part.length) > .1) faults.reflow++;
    }
    return {frames:gaps.length, p95ms:+gaps[Math.floor(gaps.length*.95)].toFixed(1),
            updates, moved, loaded, maxStep, stallPx, ...faults};
}"""


def check_notes(view):
    # Sample a syllable in each on-screen paragraph after long jumps.
    result = view.evaluate("""v => {
      const screen = v.getBoundingClientRect();
      const near = [...v.querySelectorAll('[data-part]')].filter(p => {
        const r = p.getBoundingClientRect();
        return r.top < screen.bottom && r.bottom > screen.top &&
               r.left < screen.right && r.right > screen.left;
      });
      const missing = near.filter(p => {
        const glyph = p.querySelector('.han');
        return glyph && !getComputedStyle(glyph, '::before').content.includes(glyph.dataset.zy);
      });
      return {visible:near.length, missing:missing.map(p => p.textContent.slice(0,12)),
              width:v.scrollWidth, height:v.scrollHeight};
    }""")
    assert result['visible'] and not result['missing'], result
    return result['width'], result['height']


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
    page.locator('#speed').fill('40')
    results = []
    for vertical, size in [(False, 26), (False, 48), (True, 26), (True, 48)]:
        if results:
            # Discard the prior run's synthetic frame timestamps. Opening the
            # same reader URL also checks the saved 4x and annotation settings.
            page.reload()
            view.wait_for()
            page.locator('#reader [data-action=settings]').tap()
            page.locator('#size').fill(str(size))
            if vertical and size == 26:
                page.locator('[data-value=vertical]').tap()
            page.locator('#sheet header [data-action=close]').tap()
        expect(page.locator('#toggle-zhuyin')).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('#speed')).to_have_attribute('aria-valuetext', '4.0×')
        page.evaluate('document.fonts.ready.then(() => true)')
        dimensions = check_notes(view)
        for jump in (750, 130, 450):
            page.locator('#progress').fill(str(jump))
            assert check_notes(view) == dimensions, (vertical, size, jump, 'paragraph reflow')
        cadence = view.evaluate(CADENCE, vertical)
        print('  normalized px/s (60, 120, 30 Hz)', cadence)
        result = view.evaluate(SAMPLE, vertical)
        print('  vertical' if vertical else '  horizontal', size, result, flush=True)
        results.append(result)
        assert check_notes(view) == dimensions, (vertical, size, 'playback reflow')
        expect(page.locator('#play')).to_have_attribute('aria-pressed','false')
    for result in results:
        assert result['moved'] > 40 and result['loaded'] > 0, result
        assert result['updates'] < 10, "percent label repainted repeatedly"
        for key in ('reversals', 'jumps', 'drift', 'missing', 'reflow'):
            assert result[key] == 0, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium","webkit","both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium","webkit"] if selected == "both" else [selected]):
        run(engine, test_scroll)
