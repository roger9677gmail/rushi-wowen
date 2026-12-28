"""Check the iPad 2 AppCache bundle and ES5 syntax, optionally against a live URL."""
import argparse
import hashlib
import json
import posixpath
import re
import ssl
import subprocess
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1] / "ipad2"
MANIFEST = "offline.appcache"
SCRIPTS = {"reader.js", "offline.js", "app.js"}
ACORN = """
const parse = require('internal/deps/acorn/acorn/dist/acorn').parse;
const sources = JSON.parse(require('fs').readFileSync(0, 'utf8'));
for (const [name, source] of Object.entries(sources)) {
    try { parse(source, {ecmaVersion: 5}); }
    catch (e) { console.error(name + ': ' + e.message); process.exitCode = 1; }
}
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def resource(value, parent="index.html"):
    # AppCache matches exact URLs. Use only relative, stable paths in the bundle.
    require(not re.search(r"[:?#\\\s]", value) and not value.startswith("/"), f"Invalid path: {value}")
    name = posixpath.normpath(posixpath.join(posixpath.dirname(parent), value))
    require(not name.startswith("../") or name.startswith("../assets/"), f"Outside app: {value}")
    return "./" if name == "." else name


def parse_manifest(content):
    lines = content.decode("utf-8-sig").splitlines()
    require(lines and lines[0] == "CACHE MANIFEST", "Missing CACHE MANIFEST signature")
    urls, network, section = set(), [], "CACHE:"
    for line in map(str.strip, lines[1:]):
        if not line or line.startswith("#"):
            continue
        if line in ("CACHE:", "NETWORK:"):
            section = line
        elif section == "NETWORK:":
            network.append(line)
        else:
            urls.add(resource(line))
    require(network == ["*"], "Expected NETWORK: *")
    missing = {"./", "index.html", "data/index.json", *SCRIPTS} - urls
    require(not missing, f"Missing cache entries: {sorted(missing)}")
    return urls


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.name = name
        self.manifest = None
        self.refs = set()
        self.scripts = {}
        self.styles = []
        self.tag = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.manifest = attrs.get("manifest")
        elif tag == "link":
            if set(attrs.get("rel", "").split()) & {"stylesheet", "icon", "apple-touch-icon", "preload", "manifest"}:
                self.refs.add(attrs["href"])
        elif tag in ("img", "source", "script") and "src" in attrs:
            self.refs.add(attrs["src"])
        elif tag == "a" and self.name == "index.html" and attrs.get("href", "").endswith(".html"):
            self.refs.add(attrs["href"])
        if tag == "script":
            require(attrs.get("type") != "module", "iOS 9 cannot load module scripts")
            if "src" not in attrs and "json" not in attrs.get("type", ""):
                self.tag = "script"
        if tag == "style":
            self.tag = "style"
        if "style" in attrs:
            self.styles.append(attrs["style"])

    def handle_data(self, data):
        if self.tag == "script":
            self.scripts[f"{self.name} line {self.getpos()[0]}"] = data
        elif self.tag == "style":
            self.styles.append(data)

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.tag = None


def check_assets(files):
    scripts, styles, refs = {}, {}, set()
    for name, data in files.items():
        if name.endswith(".html"):
            page = Page(name)
            page.feed(data.decode("utf-8"))
            required = {resource(r, name) for r in page.refs if not r.startswith("data:")}
            if name == "index.html":
                require(page.manifest and resource(page.manifest) == MANIFEST, "Wrong HTML manifest attribute")
                require(SCRIPTS <= required, f"Missing script references: {sorted(SCRIPTS - required)}")
            refs.update(required)
            scripts.update(page.scripts)
            styles[name] = "\n".join(page.styles)
        elif name.endswith(".webmanifest"):
            manifest = json.loads(data)
            refs.update(resource(icon["src"], name) for icon in manifest.get("icons", []))
        elif name.endswith(".css"):
            styles[name] = data.decode("utf-8")
        elif name.endswith(".js") and name != "sw.js":
            scripts[name] = data.decode("utf-8")
    for name, css in styles.items():
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        for ref in re.findall(r"""(?:url\(\s*|@import\s+)['"]?([^'")\s]+)""", css, re.I):
            if not ref.startswith(("data:", "#")):
                refs.add(resource(ref.split("#")[0], name))
    missing = refs - files.keys()
    require(not missing, f"HTML/CSS assets missing from AppCache: {sorted(missing)}")
    subprocess.run(["node", "--expose-internals", "-e", ACORN], check=True,
                   input=json.dumps(scripts).encode("utf-8"))
    print(f"HTML/CSS assets present, {len(scripts)} scripts passed ES5 parsing")


def check_catalog(files):
    catalog = json.loads(files["data/index.json"])
    version = catalog.pop("version")
    digest = hashlib.sha256(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    volumes = set()
    books = catalog["books"]
    require(len(books) == len({book["id"] for book in books}) == 9, "Expected nine books")
    for book in books:
        require(book["volumes"], f"Missing volumes for {book['id']}")
        for volume in book["volumes"]:
            name = volume["file"]
            require(name in files and name not in volumes, f"Missing or duplicate volume: {name}")
            volumes.add(name)
            raw = files[name]
            digest.update(raw)
            rows = json.loads(raw)
            require(len(raw) == volume["bytes"] and len(rows) == volume["lines"], f"Size or lines: {name}")
            require(all(0 <= c["line"] < len(rows) for c in volume["chapters"]), f"Chapter index: {name}")
            words = sum(len(codes) // 2 for _, codes, kind in rows if kind == "p")
            require(words == volume["words"], f"Word count: {name}")
    require(len(volumes) == 99, f"Expected 99 volumes, got {len(volumes)}")
    require(digest.hexdigest()[:16] == version, "Data version does not match catalog and volumes")
    print(f"{len(books)} books, {len(volumes)} volumes, data version {version}")


def check_live(base, files):
    context = ssl.create_default_context()

    def fetch(name):
        url = urljoin(base.rstrip("/") + "/", name)
        with urlopen(url, timeout=30, context=context) as response:
            if name == MANIFEST:
                mime = response.headers.get_content_type()
                require(mime == "text/cache-manifest", f"{url} served as {mime}")
            actual = response.read()
        expected = files[name]
        if name == "./" or name.endswith((".html", ".css", ".js", ".json", ".appcache", ".svg", ".txt", ".webmanifest")):
            actual, expected = (s.replace(b"\r\n", b"\n") for s in (actual, expected))
        require(actual == expected, f"Live content differs: {url}")

    fetch(MANIFEST)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(fetch, sorted(files.keys() - {MANIFEST})))
    print(f"Live manifest MIME and all {len(files)} URLs match {base}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", metavar="URL", help="deployed iPad 2 directory URL")
    args = parser.parse_args()
    manifest = (ROOT / MANIFEST).read_bytes()
    urls = parse_manifest(manifest)
    files = {name: (ROOT / ("index.html" if name == "./" else name)).read_bytes() for name in urls}
    files[MANIFEST] = manifest
    # Count both HTML URL aliases, since each can occupy a cache entry.
    total = sum(map(len, files.values()))
    require(total < 5_000_000, f"Bundle too large: {total:,} bytes")
    print(f"{len(urls)} AppCache entries + manifest, {total:,} bytes")
    check_catalog(files)
    check_assets(files)
    if args.live:
        check_live(args.live, files)


if __name__ == "__main__":
    main()
