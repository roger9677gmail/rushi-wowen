"""Build the 80-fascicle Avatamsaka text, with pinned Wikisource revisions.

Requires Python 3.10+, lxml and requests. Run python tools/build_huayan.py.
Only original Buddhist scripture is collected, excluding web menus and notes.
"""
import json
import re
import time
from pathlib import Path

import requests
from lxml import html


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "work" / "huayan"
OUTPUT = ROOT / "work" / "canon" / "huayan.json"
URL = "https://zh.wikisource.org/zh-hant/大方廣佛華嚴經八十卷"
REVISION = (
    2307638, 11122731, 202820, 202847, 2273182, 203105, 203114, 206785, 206787, 206788,
    206789, 206790, 206795, 206796, 206797, 210308, 210309, 210310, 210311, 210312,
    210313, 210315, 210316, 101525, 101519, 101516, 101513, 101510, 101509, 101508,
    101507, 101506, 101505, 101500, 101499, 101498, 101496, 101492, 101490, 101487,
    101484, 101481, 101478, 101474, 101473, 101472, 101367, 101364, 101365, 101468,
    101465, 405540, 101459, 101456, 101453, 101450, 101447, 101444, 101441, 101436,
    101433, 2353759, 2353760, 2353761, 2353762, 2353763, 2353765, 2353766, 2353767, 2353768,
    2353769, 2353770, 2353771, 2353772, 2353774, 2353775, 2353777, 2353779, 2353781, 2353782,
)
COUNTS = (
    5387, 6627, 6716, 7317, 5690, 8075, 7860, 6541, 6876, 5654,
    4932, 6447, 7479, 6929, 6179, 8694, 9081, 5489, 7852, 7172,
    5333, 8457, 7473, 7469, 7386, 7640, 8410, 9523, 5567, 6283,
    7917, 5240, 5366, 8031, 6104, 5321, 6984, 8273, 8387, 5664,
    5606, 6873, 8838, 9331, 5888, 6420, 7302, 8891, 4661, 8355,
    7384, 7342, 7167, 7039, 7044, 8248, 7885, 8743, 8752, 9912,
    7099, 7472, 7932, 7455, 7736, 9059, 7529, 9285, 7311, 7559,
    9526, 6671, 7394, 5088, 9733, 8647, 10289, 9526, 6239, 7608,
)
HAN = re.compile(r"[\u3400-\u9fff]")
BODY = re.compile(r"[\u3400-\u9fff，。、；：！「？」『』…—]+")
# Context-specific corrections verified against T0279. In particular the
# automatic traditional conversion conflates 咸 (all) and 鹹 (salty).
CORRECTIONS = {
    "[迴>迥]": "迥", "破愚癡□": "破愚癡㲉", "無明[穀-禾+卵]藏": "無明㲉藏",
    "阿少樓馱": "阿㝹樓馱", "鹹得": "咸得", "瀋水": "沈水", "十齣": "十出",
    "從捨出時": "從舍出時", "布施捨宅": "布施舍宅", "母是正後": "母是正后",
    "屍棄": "尸棄", "毘婆屍": "毘婆尸", "屍婆麼": "尸婆麼", "屍波羅蜜": "尸波羅蜜",
    "迦屍國": "迦尸國", "半月日雲滿": "半月日云滿", "苦末羅王": "苫末羅王",
    "出世一切神變廣大加持": "出生一切神變廣大加持", "眾寶帳曇": "眾寶帳雲",
    "結跏趺座": "結跏趺坐", "天城寶蝶": "天城寶堞", "了彼亙生起": "了彼互生起",
    "初發心，此身無量德所嚴": "初發心，此心無量德所嚴",
    "佛剎入一佛剎，決定無一": "佛剎入一佛剎，決定無二",
    "此欝單越": "北欝單越", "如飲食，如是種種上味": "如是飲食，如是種種上味",
}


def chinese(n):
    digits = " 一二三四五六七八九"
    tens, units = divmod(n, 10)
    return ((digits[tens] if tens > 1 else "") + ("十" if tens else "")
            + (digits[units] if units else ""))


def read(session, number, revision):
    filename = CACHE / f"{number:02}.html"
    if not filename.exists():
        response = session.get(
            f"https://zh.wikisource.org/w/index.php?oldid={revision}&variant=zh-hant", timeout=45
        )
        response.raise_for_status()
        filename.write_bytes(response.content)
        time.sleep(0.5)
    source = filename.read_text(encoding="utf-8")
    assert f"oldid={revision}" in source, f"Unexpected revision in {filename}"
    root = html.fromstring(source)
    body = max(root.xpath('//*[contains(@class,"mw-parser-output")]'), key=lambda t: len(t.text_content()))
    for ref in body.xpath('.//sup | .//style | .//*[@class="variant-tooltip"]'):
        ref.drop_tree()
    return body


def compact(tag):
    return "".join(tag.text_content().split())


def correct(line):
    for before, after in CORRECTIONS.items():
        line = line.replace(before, after)
    return line


def split_prose(line):
    if len(line) < 240:
        return [line]
    parts = []
    pending = ""
    for piece in re.split(r"(?<=[。！？；、，])(?=[^」』])", line):
        pending += piece
        if len(pending) >= 150:
            parts.append(pending)
            pending = ""
    if pending:
        parts.append(pending)
    assert "".join(parts) == line
    return parts


def parse(page, number):
    volume = "卷第" + chinese(number)
    result = []
    title = None
    for item in page:
        if not isinstance(item.tag, str):
            continue
        if item.xpath("./h2"):
            name = compact(item.xpath("./h2")[0])
            title = name if "品第" in name else None
            if title:
                result.append(dict(volume=volume, title=title, paragraphs=[]))
            continue
        if not title:
            continue
        line = compact(item)
        if not line:
            continue
        if line == "校勘":
            break
        if line in (title, "大方廣佛華嚴經" + volume, "于闐國三藏實叉難陀奉制譯", "於闐國三藏實叉難陀奉制譯"):
            continue
        lines = result[-1]["paragraphs"]
        if item.tag == "p":
            # The only parentheticals are a variant note and pronunciation glosses.
            if number in (11, 76):
                line = re.sub(r"\([^()]+\)", "", line)
            lines.extend(split_prose(correct(line)))
        elif item.tag == "dl":
            rows = [compact(t) for t in item.xpath("./dd")]
            assert "".join(rows) == line
            lines.extend(correct("".join(rows[i:i+2])) for i in range(0, len(rows), 2))
        else:
            raise ValueError((number, item.tag, line[:50]))
    assert result and all(s["paragraphs"] for s in result)
    return result


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    sections = []
    counts = []
    with requests.Session() as session:
        session.headers.update({"User-Agent": "RushiwoWen/1.3 (offline Buddhist text reader, github.com/roger9677gmail/rushi-wowen)"})
        for n, revision in enumerate(REVISION, 1):
            volume = parse(read(session, n, revision), n)
            text = "".join(s for chapter in volume for s in chapter["paragraphs"])
            assert BODY.fullmatch(text) and not re.search("校勘|華嚴經卷第|實叉難陀奉|品第", text), n
            counts.append(len(HAN.findall(text)))
            assert counts[-1] == COUNTS[n-1], (n, counts[-1])
            sections.extend(volume)
    assert len(counts) == 80 and len(sections) == 94 and sum(counts) == 588664
    names = list(dict.fromkeys(s["title"].split("之")[0] for s in sections))
    assert len(names) == 39 and all(name.endswith("品第" + chinese(n)) for n, name in enumerate(names, 1))
    assert sections[0]["paragraphs"][0].startswith("如是我聞")
    assert sections[-1]["paragraphs"][-1].endswith("慎勿於此懷疑念。」")
    book = dict(id="huayan", title="大方廣佛華嚴經", author="于闐國三藏實叉難陀奉制譯",
                url=URL, source="維基文庫", sections=sections)
    OUTPUT.write_text(json.dumps(book, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(counts)} fascicles, {len(names)} chapters, {len(sections)} sections, "
          f"{sum(counts)} Han characters, {sum(len(s['paragraphs']) for s in sections)} paragraphs")


if __name__ == "__main__":
    main()
