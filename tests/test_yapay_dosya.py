"""web_gonder, std/yapay.can, std/dosya.can (2.19.0, decision 0127)."""
import json, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
GELEN = []


def can(k, m, izin=None):
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "p.can"
        y.write_text(k, encoding="utf-8")
        komut = [sys.executable, "-m", "can", str(y), "--engine", m]
        if izin:
            komut += ["--allow", izin]
        return subprocess.run(komut, cwd=KOK, capture_output=True, text=True, encoding="utf-8")


class Sahte(BaseHTTPRequestHandler):
    def do_POST(self):
        govde = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
        GELEN.append((self.path, self.headers.get("Content-Type"), govde))
        if self.path == "/hata":
            cevap = {"error": {"message": "model yok"}}
        elif self.path == "/yanki":
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(("alındı:" + govde).encode("utf-8")); return
        else:
            cevap = {"choices": [{"message": {"role": "assistant", "content": "Merhaba!\n```can\nyazdır(1)\n```\nbitti"}}]}
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(cevap, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *a):
        pass


class YapayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = HTTPServer(("127.0.0.1", 0), Sahte)
        threading.Thread(target=cls.sunucu.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.sunucu.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.shutdown(); cls.sunucu.server_close()

    def test_web_gonder(self):
        for m in ("interp", "vm"):
            GELEN.clear()
            r = can(f'yazdır(web_gonder("{self.url}/yanki", "{{\\"a\\": 1}}"))\nyazdır(web_gonder("{self.url}/yanki", "çay"))\n', m, "network.connect")
            self.assertEqual(r.stdout.splitlines(), ['alındı:{"a": 1}', "alındı:çay"], (m, r.stderr))
            self.assertEqual([g[1] for g in GELEN], ["application/json", "text/plain; charset=utf-8"])

    def test_needs_permission(self):
        for m in ("interp", "vm"):
            r = can(f'yazdır(web_gonder("{self.url}/yanki", "x"))\n', m)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("network.connect", r.stdout + r.stderr)

    def test_yapay_sor_and_kod(self):
        k = (f'içe_aktar "std/yapay.can"\nlet c = yapay_sor("{self.url}/sohbet", "selam ç")\n'
             'yazdır(c == "Merhaba!\\n```can\\nyazdır(1)\\n```\\nbitti")\nyazdır(yapay_kod_ayikla(c))\nyazdır(yapay_kod_ayikla("kod yok"))\n'
             f'yazdır(yapay_sor("{self.url}/hata", "x"))\n')
        for m in ("interp", "vm"):
            GELEN.clear()
            r = can(k, m, "network.connect")
            self.assertEqual(r.stdout.splitlines(), ["True", "yazdır(1)", "kod yok", "HATA: model yok"], (m, r.stderr))
            govde = json.loads(GELEN[0][2])
            self.assertEqual(govde["messages"], [{"role": "user", "content": "selam ç"}])
            self.assertIs(govde["stream"], False)
            self.assertAlmostEqual(govde["temperature"], 0.7)

    def test_istek_with_system(self):
        r = can('içe_aktar "std/yapay.can"\nyazdır(yapay_istek("m", "kısa yaz", "ne?"))\n', "vm")
        g = json.loads(r.stdout)
        self.assertEqual(g["model"], "m")
        self.assertEqual([x["role"] for x in g["messages"]], ["system", "user"])


class DosyaTests(unittest.TestCase):
    def test_paths(self):
        k = ('içe_aktar "std/dosya.can"\nyazdır(yol_birlestir("a/b/", "/c.txt"))\nyazdır(yol_birlestir("", "x"))\nyazdır(dosya_adi("a/b/c.tar.gz"))\n'
             'yazdır(dizin_adi("a/b/c.txt"))\nyazdır(dizin_adi("c.txt") == "")\nyazdır(uzanti("a/b/c.tar.gz"))\nyazdır(uzanti(".gizli") == "")\n'
             'yazdır(uzantisiz_ad("x/c.txt"))\nyazdır(uzanti_degistir("x/c.txt", "md"))\nyazdır(uzanti_degistir("x/c", "md"))\n'
             'yazdır(uzunluk(uzantiya_gore(["a.can", "b.txt", "c.can"], "can")))\nyazdır(uzunluk(satirlara_bol("a\\r\\nb\\n")))\n')
        beklenen = ["a/b/c.txt", "x", "c.tar.gz", "a/b", "True", "gz", "True", "c", "x/c.md", "x/c.md", "2", "2"]
        for m in ("interp", "vm"):
            r = can(k, m)
            self.assertEqual(r.stdout.splitlines(), beklenen, (m, r.stderr))
