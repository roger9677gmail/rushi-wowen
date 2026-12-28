"""Check visible iPad reader rows under 4x playback, offline in both engines.

DOM geometry and rAF intervals reveal jumps and visible row invalidation. They
cannot establish whether the GPU on a particular physical iPad drops a frame.
"""
import argparse

from check_ipad2 import LANDSCAPE, PORTRAIT, install, ready
from check_reader import run


SAMPLE = r"""async ({vertical, notes}) => {
    const stage = document.getElementById('stage'), play = document.getElementById('play');
    const source = await (await fetch('data/diamond-1.json')).json();
    const volume = source.map(row => row[0]).join('');
    const bounds = stage.getBoundingClientRect();
    const extent = vertical ? bounds.width : bounds.height;
    const pos = rect => vertical ? bounds.right - rect.right : rect.top - bounds.top;
    const raf = window.requestAnimationFrame, cancel = window.cancelAnimationFrame;
    const next = () => new Promise(resolve => raf.call(window, resolve));
    const gaps = [];
    const faults = {reverse:0, jumps:0, gaps:0, replaced:0, misplaced:0, rewrites:0};
    let previous = [], distance = 0, pitch, maxStep = 0;
    function sample(dt) {
        const rows = Array.from(stage.querySelectorAll('.lr-row'), node => {
            const box = node.getBoundingClientRect();
            const start = pos(box);
            return {node, start, end:start + (vertical ? box.width : box.height),
                    layout:[node.style.top, node.style.left, node.style.right].join('|')};
        }).filter(r => r.end > 0 && r.start < extent).sort((a,b) => a.start - b.start);
        if (rows.length < 3) throw Error('Too few visible rows');
        if (!pitch) pitch = rows[1].start - rows[0].start;
        if (rows[0].start > pitch || extent - rows[rows.length-1].end > pitch) faults.gaps++;
        const prior = new Map(previous.map(r => [r.node, r]));
        let step, changed = false, entered = false;
        for (const [i, r] of rows.entries()) {
            if (i && Math.abs(r.start - rows[i-1].start - pitch) > 1) faults.gaps++;
            const p = prior.get(r.node);
            r.text = r.node.textContent;
            r.first = r.node.firstElementChild;
            if (!r.text || !r.first) throw Error('Empty visible row');
            if (!p) {
                entered = true;
                if (notes && r.node.querySelector('.lr-han:not([data-zy])')) throw Error('Missing notes');
                continue;
            }
            if (r.text !== p.text || r.first !== p.first) faults.replaced++;
            if (p.layout !== r.layout) changed = true;
            const delta = p.start - r.start;
            if (step === undefined) step = delta;
            else if (Math.abs(delta - step) > .1) faults.misplaced++;
            prior.delete(r.node);
        }
        if (entered && !volume.includes(rows.map(r => r.text).join('')))
            throw Error('Visible text does not match consecutive volume text');
        if (previous.length) {
            if (step === undefined) throw Error('All visible rows replaced');
            if (changed) faults.rewrites++;
            for (const r of prior.values()) {
                if (r.end - step > .1 && r.start - step < extent - .1) faults.replaced++;
            }
            if (step < -.1) faults.reverse++;
            // 4x, 48px, narrow columns: allow 300 px/s plus pixel rounding.
            if (step > 1 + .30 * dt) faults.jumps++;
            distance += step;
            maxStep = Math.max(maxStep, step);
        }
        previous = rows;
    }

    // A short run with actual browser paints. Timings are diagnostic only.
    play.click();
    let last = await next(), start = last;
    sample(0);
    while (last - start < 1500) {
        const t = await next();
        sample(t-last);
        gaps.push(t-last);
        last = t;
    }
    play.click();
    const live = distance;
    gaps.sort((a,b)=>a-b);

    // Advance the same reader via deterministic ticks, spanning multiple
    // virtualized row batches without waiting for 20+ seconds per mode.
    let id = 0, callbacks = new Map();
    window.requestAnimationFrame = fn => { callbacks.set(++id,fn); return id; };
    window.cancelAnimationFrame = key => callbacks.delete(key);
    try {
        play.click();
        let clock = performance.now();
        for (let i = 0; i < 1000 && distance - live < pitch * 15; i++) {
            const queue = [...callbacks.values()];
            callbacks.clear();
            if (!queue.length) throw Error('Playback stopped');
            // The UI may stall briefly on older tablets. A late tick should
            // move at most as far as an ordinary 40 ms step.
            clock += i === 12 ? 250 : 40;
            for (const fn of queue) fn(clock);
            sample(40);
        }
        play.click();
    } finally {
        window.requestAnimationFrame = raf;
        window.cancelAnimationFrame = cancel;
    }
    const before = stage.querySelector('.lr-row');
    const paused = pos(before.getBoundingClientRect());
    await next();
    await next();
    if (!before.isConnected || pos(before.getBoundingClientRect()) !== paused) throw Error('Pause failed');
    return {frames:gaps.length, p95ms:+gaps[Math.floor(gaps.length*.95)].toFixed(1),
            livePx:Math.round(live), rows:Math.floor((distance-live)/pitch), maxStep,
            ...faults};
}"""


def check_scroll(page):
    results = []
    page.set_viewport_size(PORTRAIT)
    url = install(page)
    page.goto(url)
    ready(page)
    page.locator('[data-id=diamond]').tap()
    page.locator("#stage .lr-row").first.wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    page.locator("#speed").fill("40")
    assert "4.0" in page.locator("#rate").text_content()
    for vertical in (False, True):
        if vertical:
            page.set_viewport_size(LANDSCAPE)
            page.locator("#reading .gear").tap()
            page.locator("#size").fill("32")
            page.locator("[data-action=vertical]").tap()
            page.locator("[data-action=close]").tap()
            page.locator(".lr-vertical").wait_for()
        for notes, size in ((False, 32), (True, 32), (True, 48)):
            if size == 48:
                page.locator("#reading .gear").tap()
                page.locator("#size").fill("48")
                page.locator("[data-action=close]").tap()
            assert page.locator("#size").input_value() == str(size)
            if (page.locator("#notes").get_attribute("aria-pressed") == "true") != notes:
                page.locator("#notes").tap()
            page.locator("#progress").fill("320")
            page.wait_for_timeout(330)
            assert bool(page.locator("#stage [data-zy]").count()) == notes
            result = page.evaluate(SAMPLE, {"vertical": vertical, "notes": notes})
            print("  vertical" if vertical else "  horizontal", size, "notes" if notes else "plain",
                  result, flush=True)
            results.append(result)
    for result in results:
        assert result["livePx"] > 20 and result["rows"] >= 14, result
        for key in ("reverse", "jumps", "gaps", "replaced", "misplaced", "rewrites"):
            assert result[key] == 0, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_scroll)
