"""Pack the nine existing scriptures for the iOS 9 reader, using only Python's stdlib.

One file per volume. Each row is [text, reading codes, kind]. Each Han character
uses two base-36 digits indexing the shared syllables in data/index.json. Other
characters (including punctuation) do not consume a reading. Chapter line indices
start at zero and include the title, volume name (if present) and translator.
"""
import argparse
import hashlib
import json
import re
from itertools import groupby
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
SHORT = {"lotus": "觀世音菩薩普門品", "samantabhadra": "普賢行願品"}
# The main edition shows these three volume names only in the contents list.
VOLUME_READINGS = {"上卷": "ㄕㄤˋ ㄐㄩㄢˋ", "中卷": "ㄓㄨㄥ ㄐㄩㄢˋ", "下卷": "ㄒㄧㄚˋ ㄐㄩㄢˋ"}


def source(name):
    raw = (ROOT / "data" / (name + ".js")).read_text(encoding="utf-8")
    return json.loads(raw.split("window.", 1)[1].split("=", 1)[1].strip().removesuffix(";"))


def pack(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def build():
    short, canon = source("zhuyin"), source("canon-zhuyin")
    # Reuse the curated pronunciations, including variant readings in context.
    syllables = list(canon["syllables"])
    sounds = set(" ".join(line for rows in short.values() for line in rows).split())
    for pair in VOLUME_READINGS.values():
        sounds.update(pair.split())
    syllables.extend(sorted(sounds.difference(syllables)))
    if len(syllables) > 36 * 36:
        raise ValueError("Too many syllables for two base-36 digits")
    codes = {s: DIGITS[i // 36] + DIGITS[i % 36] for i, s in enumerate(syllables)}

    def line(text, reading, kind):
        # Long books store one private-use code point per syllable.
        if reading and ord(reading[0]) >= 0xE000:
            reading = [canon["syllables"][ord(c) - 0xE000] for c in reading]
        else:
            reading = reading.split()
        if len(HAN.findall(text)) != len(reading):
            raise ValueError(f"Missing or extra reading in {text[:20]}")
        return [text, "".join(codes[s] for s in reading), kind]

    files, books = {}, []
    for group, name in (("四合經", "four"), ("單行經典", "more"), ("長篇經典", "canon")):
        for raw in source(name):
            key = raw["id"]
            book = {k: raw[k] for k in ("id", "title", "author", "url")}
            book.update(group=group, shortTitle=SHORT.get(key, raw["title"]), volumes=[])
            books.append(book)
            indexed = canon.get(key)
            flat = iter(short.get(key, []))
            title = line(raw["title"], indexed["title"] if indexed else next(flat), "title")
            author = line(raw["author"], indexed["author"] if indexed else next(flat), "author")
            sections = enumerate(raw["sections"])
            for volume, parts in groupby(sections, lambda item: item[1].get("volume", "")):
                rows, chapters = [title], []
                for i, section in parts:
                    block = indexed["sections"][i] if indexed else None
                    if len(rows) == 1:
                        if volume:
                            sounds = block[0] if block else VOLUME_READINGS[volume]
                            rows.append(line(volume, sounds, "volume"))
                        rows.append(author)
                    if section["title"]:
                        chapters.append({"title": section["title"], "line": len(rows)})
                        rows.append(line(section["title"], block[1] if block else next(flat), "heading"))
                    for j, text in enumerate(section["paragraphs"]):
                        link = raw.get("navigation", {}).get(str(j))
                        if link:
                            chapters.append({"title": link, "line": len(rows)})
                        rows.append(line(text, block[j + 2] if block else next(flat), "p"))
                path = f"data/{key}-{len(book['volumes']) + 1}.json"
                files[path] = pack(rows)
                words = sum(len(code) // 2 for _, code, kind in rows if kind == "p")
                book["volumes"].append(dict(name=volume, file=path, bytes=len(files[path]),
                                            words=words, lines=len(rows), chapters=chapters))
            if next(flat, None) is not None:
                raise ValueError(f"Unused readings in {key}")
            book["words"] = sum(v["words"] for v in book["volumes"])

    index = dict(syllables=syllables, books=books)
    # Include lookup data, metadata and all volume contents in the offline cache key.
    digest = hashlib.sha256(pack(index))
    for content in files.values():
        digest.update(content)
    index["version"] = digest.hexdigest()[:16]
    files["data/index.json"] = pack(index)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify existing files without writing")
    args = parser.parse_args()
    files = build()
    for name, content in files.items():
        path = ROOT / "ipad2" / name
        if args.check:
            if not path.exists() or path.read_bytes() != content:
                raise SystemExit(f"Missing or outdated: {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    size = sum(map(len, files.values()))
    print(f"{len(files) - 1} volumes + index, {size:,} bytes")


if __name__ == "__main__":
    main()
