"""CAN ile web sitesi (2.8.4, karar 0108): yerel web sunucusu.

  can sunucu [klasör] [--port 8000] [--herkes]    klasördeki dosyaları (HTML, CSS, resim) sunar
  can web program.can [--port 8000] [--allow ...]  her istekte program.can içindeki
                                                    fn istek(yol: metin, sorgu: metin): metin  işlevini çağırır

Güvenlik: sunucu varsayılan olarak yalnızca bu bilgisayardan (127.0.0.1) erişilebilir; başkalarının erişmesi için
açıkça --herkes gerekir. Dinamik sitede program, yalnızca verdiğin izinlerle çalışır (varsayılan: console.write).
"""
from __future__ import annotations

import http.server
import re
import socketserver
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .engine import run_program
from .errors import CANError

MARKER = "\u0001CAN-YANIT\u0001"
MAX_BODY = 64 * 1024
MAX_STEPS = 20_000_000


def can_literal(text: str) -> str:
    """Metni CAN metin sabitine çevirir; her şüpheli karakter kaçışlanır, böylece istekten kod sızamaz."""
    parts = []
    for ch in text:
        if re.fullmatch(r"[A-Za-z0-9 _./:=&%+\-]", ch):
            parts.append(ch)
        elif ord(ch) < 0x100:
            parts.append("\\x%02x" % ord(ch))
        elif ord(ch) < 0x10000:
            parts.append("\\u%04x" % ord(ch))
        else:
            parts.append("\\U%08x" % ord(ch))
    return '"' + "".join(parts) + '"'


def parse_response(text: str):
    """Programın yanıtını (durum, içerik türü, gövde) olarak çözer.
    İlk satır `DURUM 404` ise durum kodu o olur; gövde < ile başlıyorsa html, { ya da [ ile başlıyorsa json, yoksa düz metindir."""
    status = 200
    m = re.match(r"DURUM (\d{3})\n?", text)
    if m:
        status = int(m.group(1))
        text = text[m.end():]
    head = text.lstrip()[:1]
    ctype = "text/html" if head == "<" else "application/json" if head in ("{", "[") else "text/plain"
    return status, ctype + "; charset=utf-8", text


class SiteProgram:
    """`istek` işlevi olan bir CAN programı; her istek için yeniden çalıştırılır (durum tutmaz)."""

    def __init__(self, source: str, root: Path, grants=frozenset({"console.write"}), sandbox=None):
        self.source, self.root, self.grants = source, Path(root), frozenset(grants)
        self.sandbox = sandbox or (self.root / ".can_sandbox")
        self.lock = threading.Lock()

    def answer(self, path: str, query: str) -> tuple:
        program = self.source + f"\nyazdır({can_literal(MARKER)})\nyazdır(istek({can_literal(path)}, {can_literal(query)}))\n"
        lines = []
        try:
            with self.lock:
                run_program(program, grants=self.grants, sandbox=str(self.sandbox), root=self.root, output=lines.append,
                            max_steps=MAX_STEPS)
        except CANError as exc:
            return 500, "text/plain; charset=utf-8", f"CAN hatası: {exc}"
        except Exception as exc:
            return 500, "text/plain; charset=utf-8", f"CAN hatası: {exc}"
        text = "\n".join(str(l) for l in lines)
        if MARKER not in text:
            return 500, "text/plain; charset=utf-8", "Program yanıt üretmedi (fn istek tanımlı mı?)."
        return parse_response(text.split(MARKER, 1)[1].lstrip("\n"))


def make_handler(program: SiteProgram = None, directory: Path = None):
    class Handler(http.server.SimpleHTTPRequestHandler):
        server_version = "CAN-Web"

        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(directory) if directory else None, **k)

        def log_message(self, fmt, *args):
            self.server.log(fmt % args)

        def _dynamic(self, body=""):
            parts = urlsplit(self.path)
            query = parts.query
            if body:
                query = (query + "&" if query else "") + body
            status, ctype, text = program.answer(parts.path, query)
            data = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def do_GET(self):
            if program is None:
                return super().do_GET()
            self._dynamic()

        def do_HEAD(self):
            if program is None:
                return super().do_HEAD()
            self._dynamic()

        def do_POST(self):
            if program is None:
                self.send_error(405)
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                n = 0
            if n > MAX_BODY:
                self.send_error(413)
                return
            self._dynamic(self.rfile.read(n).decode("utf-8", "replace"))

    return Handler


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def log(self, message: str) -> None:
        print(message, flush=True)


def create_server(program: SiteProgram = None, directory: Path = None, port: int = 8000, everyone: bool = False) -> Server:
    host = "0.0.0.0" if everyone else "127.0.0.1"
    return Server((host, port), make_handler(program, directory))


def main(argv: list) -> int:
    import argparse
    p = argparse.ArgumentParser(prog="can sunucu|web")
    p.add_argument("hedef", nargs="?", default=".", help="sunucu: klasör; web: program.can")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--herkes", action="store_true", help="ağdaki başka cihazlar da erişsin (varsayılan: yalnızca bu bilgisayar)")
    p.add_argument("--allow", default="", help="web: programa verilecek izinler")
    p.add_argument("--mod", choices=["sunucu", "web"], default="sunucu")
    a = p.parse_args(argv)
    try:
        if a.mod == "web":
            yol = Path(a.hedef)
            program = SiteProgram(yol.read_text(encoding="utf-8"), yol.resolve().parent,
                                  frozenset({"console.write"}) | frozenset(x.strip() for x in a.allow.split(",") if x.strip()))
            server = create_server(program=program, port=a.port, everyone=a.herkes)
        else:
            klasor = Path(a.hedef)
            if not klasor.is_dir():
                print(f"Klasör bulunamadı: {klasor}")
                return 1
            server = create_server(directory=klasor.resolve(), port=a.port, everyone=a.herkes)
    except (OSError, CANError) as exc:
        print(f"Sunucu başlatılamadı: {exc}")
        return 1
    adres = "0.0.0.0 (ağdaki herkes)" if a.herkes else "127.0.0.1"
    print(f"CAN sunucusu çalışıyor: http://localhost:{a.port}/   [{adres}]   Durdurmak için Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    finally:
        server.server_close()
    return 0
