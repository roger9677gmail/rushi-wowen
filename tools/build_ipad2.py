"""Build iPad offline assets. Regenerate the manifest after any change."""
import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "ipad2"
ASSETS = ROOT / "assets"


def fonts():
    from fontTools.ttLib import TTFont
    from fontTools import subset
    from fontTools.varLib.instancer import instantiateVariableFont
    # Safari 9 reads WOFF, but does not support the main app's variable WOFF2.
    for src, dst in (("sutra", "marks"), ("extra", "extra"), ("rare", "rare")):
        font = TTFont(ASSETS / (src + ".woff2"), recalcTimestamp=False)
        if src == "sutra":
            keep = {n for n in font.getBestCmap() if not chr(n).encode("cp950", "ignore")}
            keep.update(range(0x3105, 0x312a))
            keep.update(map(ord, "如是我聞四合經典書藏單行長篇金剛般若波羅蜜藥師琉璃光來本願功德佛說阿彌陀觀世音菩薩普門品賢地大方廣華嚴妙法蓮明讀誦設定文目錄"))
            glyphs = subset.Subsetter()
            glyphs.populate(unicodes=keep)
            glyphs.subset(font)
            instantiateVariableFont(font, {"wght": 400}, inplace=True)
        font.flavor = "woff"
        font.save(DIR / (dst + ".woff"))


def credits(books):
    links = "\n".join('<li><a href="{}">{}</a></li>'.format(html.escape(book["url"]),
                      html.escape(book["title"])) for book in books)
    page = f"""<!doctype html>
<html lang="zh-Hant-TW">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>經文來源與授權 · 如是我聞</title>
<style>body{{background:#faf7ef;color:#352b23;margin:32px auto;padding:0 20px;max-width:720px;font:18px/1.8 serif}}a{{color:#963e2f}}li{{padding:5px 0}}</style></head>
<body><a href="./">返回經藏</a><h1>經文來源與授權</h1>
<p>感謝中文維基文庫貢獻者。經文依下列古譯本整理、分卷、調整用字與標點，並加上注音。注音依詞音表和語境校訂，未逐字核對和裕紙本。底本連結需連網開啟。</p>
<ul>{links}</ul>
<p>經文整理依 <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hant">CC BY-SA 4.0</a> 分享。
<a href="https://github.com/roger9677gmail/rushi-wowen/tree/main/data">版本與校訂紀錄</a></p>
<p>注音資料使用 <a href="pypinyin-LICENSE.txt">pypinyin</a> 建立。補字字型取自
<a href="OFL.txt">Noto Serif TC</a>、<a href="extra-OFL.txt">Noto Serif CJK TC</a>、
<a href="rare-LICENSE.txt">花園明朝 B</a>，依 SIL OFL 1.1 授權。</p></body></html>
"""
    (DIR / "sources.html").write_bytes(page.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts", action="store_true", help="rebuild WOFF files with fonttools[woff]")
    parser.add_argument("--zip", action="store_true", help="export a portable folder for a LAN web server")
    args = parser.parse_args()
    if args.fonts:
        fonts()
    index = json.loads((DIR / "data/index.json").read_bytes())
    credits(index["books"])
    for name in ("OFL.txt", "extra-OFL.txt", "rare-LICENSE.txt"):
        shutil.copyfile(ASSETS / name, DIR / name)
    shutil.copyfile(ROOT / "data/pypinyin-LICENSE.txt", DIR / "pypinyin-LICENSE.txt")
    shutil.copyfile(ASSETS / "icon-180.png", DIR / "icon.png")
    files = ["./", "index.html", "reader.js", "reader.css", "app.js", "offline.js",
             "style.css", "hills.svg", "manifest.webmanifest", "icon.png", "marks.woff",
             "extra.woff", "rare.woff", "sources.html", "OFL.txt", "extra-OFL.txt",
             "rare-LICENSE.txt", "pypinyin-LICENSE.txt", "data/index.json"]
    files.extend(v["file"] for book in index["books"] for v in book["volumes"])
    digest = hashlib.sha256()
    sw = DIR / "sw.js"
    code = re.sub(r"const build = '[0-9a-f]+';", "const build = 'BUILD';", sw.read_text(encoding="utf-8"))
    digest.update(code.encode())
    for name in files[1:]:
        digest.update(name.encode())
        content = (DIR / name).read_bytes()
        digest.update(content if name.endswith((".woff", ".png")) else content.replace(b"\r\n", b"\n"))
    build = digest.hexdigest()[:16]
    manifest = f"CACHE MANIFEST\n# build {build}\n\nCACHE:\n" + "\n".join(files) + "\n\nNETWORK:\n*\n"
    (DIR / "offline.appcache").write_bytes(manifest.encode())
    sw.write_bytes(code.replace("'BUILD'", repr(build)).encode())
    print(f"{len(files)} files, build {build}")
    if args.zip:
        out = ROOT / "work/ipad2-offline.zip"
        out.parent.mkdir(exist_ok=True)
        with ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
            for name in files[1:] + ["sw.js", "offline.appcache"]:
                z.write(DIR / name, "ipad2/" + name)
            z.write(ROOT / "tools/serve_ipad2.py", "serve_ipad2.py")
            z.write(ROOT / "tools/IPAD2.txt", "IPAD2.txt")
        print(out)


if __name__ == "__main__":
    main()
