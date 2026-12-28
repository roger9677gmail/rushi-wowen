"""Test the height of each Zhuyin group, including its tone, in both layouts."""
import argparse

from check_reader import ROOT, run


def check_fit(page):
    page.goto((ROOT / "index.html").as_uri())
    page.evaluate("""async () => {
        const reader = document.querySelector('#reader');
        reader.hidden = false;
        reader.classList.add('annotated');
        document.querySelector('#home').hidden = true;
        const sample = formatLine('廣宣亮妙如是的', 'ㄍㄨㄤˇ ㄒㄩㄢ ㄌㄧㄤ˙ ㄇㄧㄠˋ ㄖㄨˊ ㄕˋ ㄉㄜ˙');
        document.querySelector('#sutra').innerHTML = '<p class="noted" data-part="0">' + sample + '</p>';
        await document.fonts.ready;
    }""")
    for vertical in (False, True):
        for size in range(18, 49):
            result = page.evaluate("""([vertical, size]) => {
                document.querySelector('#reader').classList.toggle('vertical', vertical);
                document.documentElement.style.setProperty('--size', size + 'px');
                const groups = [...document.querySelectorAll('#sutra .han')].map(el => {
                    const box = el.getBoundingClientRect();
                    const letters = getComputedStyle(el, '::before');
                    const tone = getComputedStyle(el, '::after');
                    if (!letters.content.includes(el.dataset.zy)) throw Error('Missing annotation');
                    const top = style => box.top + parseFloat(style.top) + parseFloat(style.marginTop);
                    let start = top(letters), end = start + parseFloat(letters.height);
                    if (!(end > start)) throw Error('Empty annotation');
                    if (el.dataset.tone) {
                        if (tone.content === 'none' || !(parseFloat(tone.height) > 0))
                            throw Error('Missing tone');
                        start = Math.min(start, top(tone));
                        end = Math.max(end, top(tone) + parseFloat(tone.height));
                    }
                    // Check both edges so an off-center tone cannot enter the next character.
                    const center = box.top + box.height / 2;
                    return {start, end, extent: Math.max(center - start, end - center) * 2};
                });
                return {count: groups.length, extent: Math.max(...groups.map(g => g.extent)),
                        height: Math.max(...groups.map(g => g.end - g.start)),
                        gap: Math.min(groups[1].start - groups[0].end, groups[2].start - groups[1].end)};
            }""", [vertical, size])
            assert result["count"] == 7
            assert result["extent"] <= size + 0.2, (vertical, size, result)
            if vertical:
                assert result["gap"] > 1, (size, result)
                if size in (18, 26, 48):
                    print(f"  {size}px: max height {result['height']:.2f}px, min gap {result['gap']:.2f}px")
    print("  Zhuyin and tones fit within 1em from 18 to 48px in both directions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=["chromium", "webkit", "both"], default="both")
    selected = parser.parse_args().browser
    for engine in (["chromium", "webkit"] if selected == "both" else [selected]):
        run(engine, check_fit)
