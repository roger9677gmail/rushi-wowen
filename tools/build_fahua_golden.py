"""Build two ancient translations from pinned Wikisource revisions, see data/FAHUA-GOLDEN-SOURCES.md.

Python 3.10+, requests, beautifulsoup4. Run python tools/build_fahua_golden.py.
"""

import json
import re
from pathlib import Path

from build_four import compact, load_page


OUT = Path(__file__).resolve().parents[1] / "work" / "canon"
FAHUA = [
    457676, 457677, 2520529, 2184428, 2184429, 2184430, 2407344,
    2382085, 2184432, 457685, 457686, 457687, 457688, 2387571,
    457690, 2553009, 2387543, 457693, 2406577, 457695, 457696,
    457697, 1474138, 457699, 2646614, 457701, 457702, 2647867,
]
GOLDEN = [1525705, 8737762, 8737769, 8737778]
COUNTS = {
    "fahua": [
        4173, 4917, 6593, 3269, 1659, 1821, 5908, 2300, 1237, 2147, 2634, 1737,
        1195, 3225, 2777, 2018, 2668, 1305, 3060, 1498, 1124, 463, 2798, 2069,
        2062, 1227, 1714, 1689,
    ],
    "golden": [
        472, 789, 2777, 1031, 720, 5449, 184, 956, 941, 585, 1447, 1049, 1761,
        823, 1010, 1949, 3578, 1144, 418,
    ],
}
NUM = "一二三四五六七八九"
# Correct missing characters, transcription errors and conversion artifacts
# against the Taisho T09n0262. Leave the ancient translated text otherwise intact.
READINGS = {
    "阿冕樓馱": "阿㝹樓馱", "阿冕伽地": "阿㝹伽地", "鋀石": "鍮石",
    "籌量此是事": "籌量如此事", "皆當，成得佛道": "皆當，得成佛道",
    "父母念子": "父每念子", "捐除諸法": "蠲除諸法",
    "一名阿，在歡喜國": "一名阿閦，在歡喜國", "如其志樂小法": "知其志樂小法",
    "三藐三菩薩記": "三藐三菩提記", "爾時世尊重宣此義": "爾時世尊欲重宣此義",
    "窄鑿於高原": "穿鑿於高原", "裟竭羅龍王": "娑竭羅龍王",
    "於大眾中起，合掌作禮、而白佛言": "於大眾中起立，合掌作禮、而白佛言",
    "色美發黑": "色美髮黑", "發白而面皺": "髮白而面皺", "發白、面皺": "髮白、面皺",
    "無上惠": "無上慧", "羼提波羅密": "羼提波羅蜜", "鼻不匾□": "鼻不匾㔸",
    "頻婆羅、阿婆": "頻婆羅、阿閦婆", "賒□": "賒咩", "阿瑋娑覆": "阿瑋娑履",
    "毗吉利□帝": "毗吉利袠帝", "阿磨若那": "阿摩若那", "□那梨": "㝹那梨",
    "拘那覆": "拘那履", "□醯": "㝹醯", "六名多發": "六名多髮",
}


def ordinal(number):
    return ("" if number < 10 else "十" if number < 20 else "二十") + (
        NUM[number % 10 - 1] if number % 10 else "")


def load(revision):
    return load_page(f"https://zh.wikisource.org/w/index.php?oldid={revision}&variant=zh-hant")


def paragraphs(text, verse=False):
    """Keep all text in order, splitting only after punctuation."""
    if verse:
        parts = re.findall(r".+?(?:[，。！？、；：][」』]*|$)", text)
        assert "".join(parts) == text
        return ["".join(parts[i:i + 4]) for i in range(0, len(parts), 4)]
    if len(text) <= 250:
        return [text]
    lines, pending = [], ""
    for part in re.split("(?<=[。！？；])(?=[^」』])", text):
        pending += part
        if len(pending) >= 125:
            lines.append(pending)
            pending = ""
    return lines + ([pending] if pending else [])


def fahua():
    book = "妙法蓮華經"
    author = "後秦龜茲國三藏法師鳩摩羅什奉詔譯"
    sections, seen = [], set()
    for number, revision in enumerate(FAHUA, 1):
        page = load(revision)
        volume = "卷第" + NUM[sum(number > n for n in (2, 4, 7, 13, 17, 23))]
        if not sections or sections[-1]["volume"] != volume:
            assert compact(page.find("p")) == book + volume
            assert author in compact(page)
        title = None
        lines = []
        for tag in page.find_all(["p", "dl", "div", "style"], recursive=False):
            text = compact(tag)
            if not text:
                continue
            if not title:
                if tag.name == "p" and text.startswith(book) and text.endswith("品第" + ordinal(number)):
                    title = text[len(book):]
                continue
            if tag.name == "style" or text.startswith("此作品在全世界"):
                break
            # Highlighted divs can mix paragraph tags with bare text at the end.
            for block in (tag.children if tag.name == "div" else [tag]):
                text = compact(block).replace("【", "").replace("】", "")
                if not text:
                    continue
                if number == 26 and re.search(r"\S[ \t]+\S", block.text):
                    text = "、".join(block.text.split()) + "。"
                for old, new in READINGS.items():
                    if old in text:
                        text = text.replace(old, new)
                        seen.add(old)
                verse = tag.name == "dl" or (number == 25 and text.startswith("世尊妙相具"))
                lines.extend(paragraphs(text, verse))
        assert title and lines, (number, revision)
        sections.append(dict(volume=volume, title=title, paragraphs=lines))
    assert seen == READINGS.keys(), READINGS.keys() - seen
    return book, author, sections


def golden():
    book = "金光明經"
    author = "北涼三藏法師曇無讖譯"
    sections = []
    for number, revision in enumerate(GOLDEN, 1):
        page = load(revision)
        volume = "卷第" + ordinal(number)
        assert compact(page.find("h2")) == book + volume and author in compact(page)
        verse = []

        def flush():
            if verse:
                sections[-1]["paragraphs"].extend(paragraphs("".join(verse), True))
                verse.clear()

        for tag in page.find_all(["h3", "p"]):
            text = compact(tag)
            if not text:
                continue
            if text == book + volume:
                flush()
                break  # The last page continues with a separate narrative appendix.
            if tag.name == "h3":
                flush()
                assert text.startswith(book) and text.endswith("品第" + ordinal(len(sections) + 1))
                sections.append(dict(volume=volume, title=text[len(book):], paragraphs=[]))
            elif text != author:
                if "薩婆哆㖃" in text:
                    text = "、".join(tag.text.split()) + "。」"
                elif "\u3000\u3000" in tag.text or (len(text) < 20 and verse):
                    verse.append(text)
                    continue
                flush()
                sections[-1]["paragraphs"].extend(paragraphs(text))
        else:
            raise ValueError(f"Missing end title in {volume}")
    assert [s["volume"] for s in sections] == (["卷第一"] * 5 + ["卷第二"] * 4
                                                + ["卷第三"] * 6 + ["卷第四"] * 4)
    return book, author, sections


def write(key, source):
    title, author, sections = source
    texts = ["".join(section["paragraphs"]) for section in sections]
    counts = [sum(ch.isalpha() for ch in text) for text in texts]
    assert texts[0].startswith("如是我聞")
    assert texts[-1].endswith("作禮而去。")
    assert counts == COUNTS[key], (key, counts)
    assert all(s["title"].endswith("品第" + ordinal(i)) for i, s in enumerate(sections, 1))
    assert not re.search(r"[A-Za-z0-9□�]", "".join(texts))
    assert "".join(texts).count("𧂐") == 1
    if key == "fahua":
        assert texts[24].startswith("爾時無盡意菩薩") and texts[24].endswith("三藐三菩提心。")
        assert "賒咩" in texts[25] and "吉利袠帝" in texts[25] and "㝹醯" in texts[25]
    else:
        assert "薩婆哆㖃" in texts[7] and "阿㝹婆羅尼" in texts[7]
    result = dict(id=key, title=title, author=author, source="維基文庫",
                  url=f"https://zh.wikisource.org/zh-hant/{title}", sections=sections)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{key}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                    encoding="utf-8", newline="\n")
    print(key, len(sections), sum(counts), counts)


if __name__ == "__main__":
    write("fahua", fahua())
    write("golden", golden())
