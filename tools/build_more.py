"""Rebuild data/more.js from four pinned Chinese Wikisource revisions.

Requires Python 3.10+, requests and beautifulsoup4. Run with python tools/build_more.py.
"""

import json
import re
from pathlib import Path

from build_four import compact, load_page


OUT = Path(__file__).resolve().parents[1] / "data" / "more.js"
VOLUMES = (("上卷", 2650308), ("中卷", 13955796), ("下卷", 7911942))
SAMANTABHADRA = 843429
CORRECTIONS = {
    "一作「克」": "",
    "一作「說」": "",
    "摩西首羅天": "摩醯首羅天",
    "八萬余里": "八萬餘里",
    "土地靈祁": "土地靈祇",
    "不可為諭": "不可為喻",
}


def url(revision):
    return f"https://zh.wikisource.org/w/index.php?oldid={revision}&variant=zh-hant"


def prose(text):
    """Add breaks at sentence boundaries for long paragraphs."""
    for original, replacement in CORRECTIONS.items():
        text = text.replace(original, replacement)
    if len(text) <= 250:
        return [text]
    lines = []
    pending = ""
    for part in re.split("(?<=[。！？])(?=[^」』])", text):
        pending += part
        if len(pending) >= 145:
            lines.append(pending)
            pending = ""
    if pending:
        lines.append(pending)
    return lines


def stanzas(tag):
    # Each dd contains a pair of seven-character lines.
    rows = [compact(row) for row in tag.find_all("dd")]
    assert rows and all(len(re.findall(r"[\u3400-\u9fff]", row)) == 14 for row in rows)
    return ["".join(rows[i:i + 2]) for i in range(0, len(rows), 2)]


def samantabhadra(page):
    lines = []
    reading = False
    for tag in page.find_all(["p", "dl"]):
        text = compact(tag)
        if text == "入不思議解脫境界普賢行願品":
            reading = True
        elif reading and text:
            if tag.name == "dl":
                verse = stanzas(tag)
                assert len(verse) == 62 and verse[-1].endswith("速往無量光佛剎。」")
                lines.extend(verse)
            else:
                lines.extend(prose(text))
            if text.endswith("信受奉行。"):
                break
    assert lines[0].startswith("爾時，普賢菩薩摩訶薩") and lines[-1].endswith("信受奉行。")
    assert "所有十方世界中" in "".join(lines)
    return [{"title": "", "paragraphs": lines}]


def navigation(lines):
    # Editorial links into the existing body, keyed by zero-based paragraph.
    # The list uses 懺悔業障, whereas the explanation begins 言懺除業障者.
    vows = re.findall(r"([一二三四五六七八九十])者、(.{4})", lines[0])
    assert len(vows) == 10
    links = {0: "發十大願"}
    for i, (number, name) in zip((2, 3, 4, 7, 8, 10, 11, 12, 14, 18), vows):
        assert "言" + name.replace("懺悔", "懺除") + "者" in lines[i]
        links[i] = number + "、" + name
    assert lines[19].startswith("善男子！是為菩薩摩訶薩十種大願")
    assert lines[25].endswith("而說偈言：") and lines[88].endswith("信受奉行。")
    links.update({19: "受持功德", 25: "普賢廣大願王清淨偈", 88: "信受奉行"})
    return links


def ksitigarbha(page, volume):
    sections = []
    for tag in page.find_all(["p", "dl", "h2"]):
        text = compact(tag)
        if not text:
            continue
        if tag.name == "h2" and "品第" in text:
            sections.append({"title": text, "volume": volume, "paragraphs": []})
        elif sections and tag.name == "dl":
            if text.startswith("地藏菩薩本願經卷"):
                break
            sections[-1]["paragraphs"].extend(stanzas(tag))
        elif sections and tag.name == "p":
            sections[-1]["paragraphs"].extend(prose(text))
    return sections


def counts(sections):
    return [len(re.findall(r"[\u3400-\u9fff]", "".join(s["paragraphs"]))) for s in sections]


def main():
    first = samantabhadra(load_page(url(SAMANTABHADRA)))
    second = []
    for volume, revision in VOLUMES:
        second.extend(ksitigarbha(load_page(url(revision)), volume))
    assert counts(first) == [5479]
    assert counts(second) == [
        2194, 680, 955, 2033, 823, 1902, 982, 1715, 745, 1003, 556, 2335, 1025
    ]
    assert [s["volume"] for s in second] == ["上卷"] * 4 + ["中卷"] * 5 + ["下卷"] * 4
    assert [s["title"].split("品第")[1] for s in second] == "一 二 三 四 五 六 七 八 九 十 十一 十二 十三".split()
    assert second[0]["paragraphs"][0].startswith("如是我聞")
    assert second[-1]["paragraphs"][-1].endswith("合掌而退。")
    books = [
        dict(
            id="samantabhadra", title="大方廣佛華嚴經普賢行願品",
            author="唐罽賓國三藏般若奉詔譯", source="維基文庫",
            url=url(SAMANTABHADRA), navigation=navigation(first[0]["paragraphs"]), sections=first,
        ),
        dict(
            id="ksitigarbha", title="地藏菩薩本願經",
            author="唐于闐國三藏沙門實叉難陀譯", source="維基文庫",
            url="https://zh.wikisource.org/zh-hant/地藏菩薩本願經", sections=second,
        ),
    ]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        "// 維基文庫貢獻者，經文整理採 CC BY-SA 4.0。詳見 MORE-SOURCES.md。\n"
        "window.MORE = " + json.dumps(books, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8", newline="\n",
    )
    for book in books:
        print(book["id"], len(book["sections"]), sum(counts(book["sections"])))


if __name__ == "__main__":
    main()
