"""Compile long works and indexed Zhuyin. Run the two source importers first."""

import json
from pathlib import Path

from pypinyin import Style, pinyin

from build_zhuyin import BASE, DATA, HAN, ROOT, SYLLABLE, read_json, reading


BOOKS = {"fahua": 7, "huayan": 80, "golden": 4}
INPUT = ROOT / "work" / "canon"
# One private-use code point indexes a whole syllable. The browser decodes only
# the volume currently being read. These indices are never displayed as text.
BASE_CODE = 0xE000


def write_js(filename, name, obj):
    encoded = json.dumps(obj, ensure_ascii=False, indent=2)
    (DATA / filename).write_text(
        "// 維基文庫貢獻者，CC BY-SA 4.0。詳見 FAHUA-GOLDEN-SOURCES.md 與 HUAYAN-SOURCES.md。\n"
        f"window.{name} = {encoded};\n", encoding="utf-8", newline="\n"
    )


def load_book(key):
    raw = json.loads((INPUT / f"{key}.json").read_text(encoding="utf-8"))
    book = {k: raw[k] for k in ("id", "title", "author", "url")}
    assert book["id"] == key and book["url"].startswith("https://")
    sections = book["sections"] = []
    volumes = []
    for part in raw["sections"]:
        sec = {k: part[k] for k in ("volume", "title", "paragraphs")}
        assert sec["volume"] and sec["title"] and sec["paragraphs"] and all(sec["paragraphs"]), sec["title"]
        assert all("\n" not in p for p in sec["paragraphs"]), sec["title"]
        if not volumes or volumes[-1] != sec["volume"]:
            volumes.append(sec["volume"])
        sec["words"] = sum(len(HAN.findall(p)) for p in sec["paragraphs"])
        assert sec["words"] > 0, sec["title"]
        sections.append(sec)
    assert len(volumes) == len(set(volumes)) == BOOKS[key], (key, volumes)
    print(key, len(volumes), "volumes,", len(sections), "headings,", sum(s["words"] for s in sections), "body characters")
    return book


def main():
    books = [load_book(key) for key in BOOKS]
    lexicon = {}
    for source in ("medicine", "names", "more", "canon"):
        lexicon.update(read_json(source + "-phrases.json"))
    pairs = sorted(((k, v.split()) for k, v in lexicon.items()), key=lambda item: len(item[0]))
    for word, phones in pairs:
        assert len(word) == len(phones) and all(SYLLABLE.fullmatch(p) for p in phones), (word, phones)
    raw = json.dumps(books, ensure_ascii=False)
    chars = {c: pinyin(c, style=Style.BOPOMOFO)[0][0] for c in set(HAN.findall(raw))}
    chars.update(BASE)
    codes = {}

    def encode(line):
        sounds = reading(line, chars, pairs).split()
        assert len(sounds) == len(HAN.findall(line))
        return "".join(codes.setdefault(s, chr(BASE_CODE + len(codes))) for s in sounds)

    pronunciations = {}
    for book in books:
        pronunciations[book["id"]] = {
            "title": encode(book["title"]), "author": encode(book["author"]),
            "sections": [[encode(s["volume"]), encode(s["title"]), *map(encode, s["paragraphs"])]
                         for s in book["sections"]],
        }
    assert 0 < len(codes) < 0x1900
    pronunciations["syllables"] = list(codes)
    # Keep the library and chapter search independent of the large reading files.
    index = [dict(b, sections=[{k:v for k,v in s.items() if k != "paragraphs"}
                              for s in b["sections"]]) for b in books]
    write_js("canon-index.js", "CANON_INDEX", index)
    write_js("canon.js", "CANON", books)
    write_js("canon-zhuyin.js", "CANON_ZY", pronunciations)
    print(len(codes), "syllables")


if __name__ == "__main__":
    main()
