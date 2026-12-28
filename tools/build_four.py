"""Regenerate data/four.js from pinned Wikisource pages (Python 3, beautifulsoup4 and requests)."""

import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup


OUT = Path(__file__).resolve().parents[1] / "data" / "four.js"
BOOKS = [
    ("diamond", "金剛般若波羅蜜經", "姚秦三藏法師鳩摩羅什譯", 14228925, 5178),
    ("medicine", "藥師琉璃光如來本願功德經", "唐三藏法師玄奘奉詔譯", 14225026, 5389),
    ("amitabha", "佛說阿彌陀經", "姚秦龜茲三藏鳩摩羅什譯", 2665411, 1859),
    ("lotus", "妙法蓮華經觀世音菩薩普門品第二十五", "姚秦三藏法師鳩摩羅什譯", 2646614, 2062),
]


def load_page(url):
    response = requests.get(url, timeout=30, headers={
        "User-Agent": "RushiwoWen/0.1 (opensource buddhist texts reader for personal offline use)"
    })
    response.raise_for_status()
    page = BeautifulSoup(response.content, "html.parser", from_encoding="utf-8")
    return max(page.select(".mw-parser-output"), key=lambda item: len(item.text))


def compact(tag):
    return "".join(tag.text.split())


def diamond_sections(body):
    sections = []
    for tag in body.find_all(["h2", "h4", "p", "pre"]):
        if tag.name == "h4":
            title = compact(tag).split("『")[0]
            sections.append({"title": title, "paragraphs": []})
        elif sections and tag.name == "h2":
            break
        elif sections:
            sections[-1]["paragraphs"].append(compact(tag))
    assert len(sections) == 32 and all(section["paragraphs"] for section in sections)
    assert sections[0]["title"] == "法會因由分第一"
    assert sections[-1]["title"] == "應化非真分第三十二"
    assert any("若以色見我" in line for line in sections[25]["paragraphs"])
    return sections


def parse(book, body):
    if book == "diamond":
        return diamond_sections(body)

    lines = [compact(tag) for tag in body.find_all("p", recursive=False) if compact(tag)]
    if book == "medicine":
        lines = lines[lines.index("唐三藏法師玄奘奉詔譯") + 1:]
        assert sum(bool(re.match("「第.+?大願：", p)) for p in lines) == 12
        for index, text in enumerate(lines):
            if text.startswith(("「第九大願", "爾時，阿難問救脫菩薩言")):
                text += "」"
            lines[index] = (text.replace("佛告阿難：此法門名說", "佛告阿難：「此法門名說")
                            .replace("蚊虻等佈", "蚊虻等怖").replace("長病贏瘦", "長病羸瘦"))
        assert any("大陀羅尼曰" in line and "鞞殺逝" in line for line in lines)
        assert all(line.count("「") == line.count("」") for line in lines)
    elif book == "amitabha":
        # The material after the end title is a separate incantation and commentary.
        lines = lines[:lines.index("佛說阿彌陀經")]
        lines[1] = lines[1].replace("國衹樹", "國祇樹")
        lines[:2] = [lines[0] + lines[1]]
        assert sum("出廣長舌相" in p for p in lines) == 6
    elif book == "lotus":
        lines = lines[1:]
        i = next(i for i, line in enumerate(lines) if line.startswith("世尊妙相具"))
        verse = lines[i]
        # Four five-character lines with punctuation per stanza.
        assert len(verse) == 26 * 24 and verse.endswith("是故應頂禮。")
        lines[i:i + 1] = [verse[j:j + 24] for j in range(0, len(verse), 24)]
    return [{"title": "", "paragraphs": lines}]


def main():
    books = []
    for book, title, author, revision, expected_length in BOOKS:
        url = f"https://zh.wikisource.org/w/index.php?oldid={revision}&variant=zh-hant"
        sections = parse(book, load_page(url))
        full_text = "".join(line for section in sections for line in section["paragraphs"])
        assert full_text.startswith("爾時無盡意菩薩" if book == "lotus" else "如是我聞")
        assert full_text.endswith({"lotus": "三藐三菩提心。", "amitabha": "作禮而去。"}.get(book, "信受奉行。"))
        length = len(re.findall(r"[\u3400-\u9fff]", full_text))
        assert length == expected_length, (book, length)
        print(book, len(sections), length)
        books.append(dict(id=book, title=title, author=author, source="維基文庫", url=url, sections=sections))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        "// 維基文庫貢獻者，經文整理採 CC BY-SA 4.0。詳見 FOUR-SOURCES.md。\n"
        "window.FOUR = " + json.dumps(books, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8", newline="\n",
    )


if __name__ == "__main__":
    main()
