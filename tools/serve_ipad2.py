"""Optional local install on a trusted Wi-Fi network. No external dependencies."""
import argparse
import ipaddress
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = (HERE if (HERE / "ipad2").is_dir() else HERE.parent) / "ipad2"
MANIFEST = "offline.appcache"
TYPES = {".js": "application/javascript", ".json": "application/json",
         ".appcache": "text/cache-manifest", ".html": "text/html", ".css": "text/css",
         ".svg": "image/svg+xml", ".woff": "font/woff", ".png": "image/png",
         ".webmanifest": "application/manifest+json", ".txt": "text/plain"}


def bundle():
    rows = (ROOT / MANIFEST).read_text(encoding="utf8").split("CACHE:\n")[1].split("NETWORK:")[0]
    files = {}
    for name in rows.split() + [MANIFEST, "sw.js"]:
        url = "/" if name == "./" else "/" + name
        path = (ROOT / ("index.html" if url == "/" else name)).resolve()
        if ROOT.resolve() not in path.parents or not path.is_file():
            raise ValueError(name)
        files[url] = (TYPES[path.suffix], path.read_bytes())
    return files


class Install(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        record = self.server.files.get(urlsplit(self.path).path)
        if not record:
            self.send_error(404)
            return
        content_type, body = record
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", help="private Wi-Fi IPv4 address of this computer")
    args = parser.parse_args()
    address = args.bind
    if not address:
        choices = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                   if ipaddress.ip_address(ip).is_private and not ip.startswith("127.")]
        if len(choices) != 1:
            print("本機位址", *choices)
            address = input("請輸入這台電腦的 Wi-Fi IPv4 位址 ").strip()
        else:
            address = choices[0]
    ip = ipaddress.IPv4Address(address)
    if not ip.is_private or ip.is_unspecified or ip.is_link_local:
        parser.error("請使用本機的內網位址")
    with ThreadingHTTPServer((str(ip), 8809), Install) as server:
        server.files = bundle()
        print("在同一個可信任 Wi-Fi 的 iPad 以 Safari 開啟 http://%s:8809/" % ip, flush=True)
        print("安裝並驗證離線後，請按 Ctrl+C 關閉分享。", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
