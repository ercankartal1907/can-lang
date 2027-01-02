"""Web sunucusu ve std/web.can (2.8.4, decision 0108)."""
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from can import sunucu, yardimci

KOK = Path(__file__).resolve().parent.parent
SITE = KOK / "examples" / "web" / "site.can"


def start(program=None, directory=None):
    server = sunucu.create_server(program=program, directory=directory, port=0)
    server.log = lambda m: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return r.status, r.headers.get("Content-Type"), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), e.read().decode("utf-8")


class DynamicSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.url = start(program=sunucu.SiteProgram(SITE.read_text(encoding="utf-8"), SITE.parent))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_pages_status_and_types(self):
        status, ctype, body = get(self.url + "/")
        self.assertEqual((status, ctype), (200, "text/html; charset=utf-8"))
        self.assertIn("<h1>Merhaba!</h1>", body)
        status, ctype, body = get(self.url + "/api/saat")
        self.assertEqual((status, ctype), (200, "application/json; charset=utf-8"))
        status, _, body = get(self.url + "/yok")
        self.assertEqual(status, 404)
        self.assertIn("404", body)

    def test_query_is_decoded_and_html_escaped(self):
        _, _, body = get(self.url + "/selam?ad=Can+%3Cb%3E")
        self.assertIn("Selam Can &lt;b&gt;!", body)
        self.assertNotIn("<b>", body)
        _, _, body = get(self.url + "/kareler?n=3")
        self.assertIn("<td>3</td><td>9</td>", body)

    def test_post_form_body_reaches_the_program(self):
        req = urllib.request.Request(self.url + "/selam", data=b"ad=Ali", method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            self.assertIn("Selam Ali!", r.read().decode("utf-8"))

    def test_hostile_requests_cannot_inject_code(self):
        for kotu in ('/selam?ad=%22)%0Ayazd%C4%B1r(%22PWNED%22)%0A%23', '/%22%29%0Ayazd%C4%B1r%28%22PWNED%22%29', '/selam?ad=\\x22'):
            _, _, body = get(self.url + kotu)
            # the hostile text may appear as data, but must never run: the answer stays an ordinary page
            self.assertTrue(body.startswith("<!doctype html>") or body.startswith("DURUM") or "404" in body, kotu)
            self.assertNotIn("\nPWNED", body, kotu)
            self.assertNotIn("CAN hatası", body, kotu)

    def test_program_errors_become_500_not_crashes(self):
        server, url = start(program=sunucu.SiteProgram("fn istek(yol: metin, sorgu: metin): metin\n    döndür metin_yap(1 % 0)\nson\n", KOK))
        try:
            status, _, body = get(url + "/")
            self.assertEqual(status, 500)
            self.assertIn("CAN hatası", body)
            server2, url2 = start(program=sunucu.SiteProgram("yazdır(1)\n", KOK))
            self.assertEqual(get(url2 + "/")[0], 500)
            server2.shutdown(); server2.server_close()
        finally:
            server.shutdown(); server.server_close()

    def test_program_without_permission_cannot_read_files(self):
        server, url = start(program=sunucu.SiteProgram('fn istek(yol: metin, sorgu: metin): metin\n    döndür dosya_oku("pyproject.toml")\nson\n', KOK))
        try:
            status, _, body = get(url + "/")
            self.assertEqual(status, 500)
            self.assertIn("reddedildi", body)
        finally:
            server.shutdown(); server.server_close()

    def test_recipe_from_the_helper_serves(self):
        tarif = next(t for t in yardimci.TARIFLER if "web sitesi" in t.ad)
        server, url = start(program=sunucu.SiteProgram(tarif.ornek, KOK))
        try:
            self.assertIn("Merhaba!", get(url + "/")[2])
            self.assertEqual(get(url + "/x")[0], 404)
        finally:
            server.shutdown(); server.server_close()


class StaticSiteTests(unittest.TestCase):
    def test_serves_files_but_not_outside_the_folder(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "site").mkdir()
            (Path(d) / "site" / "index.html").write_text("<h1>statik</h1>", encoding="utf-8")
            (Path(d) / "gizli.txt").write_text("gizli", encoding="utf-8")
            server, url = start(directory=Path(d) / "site")
            try:
                self.assertIn("statik", get(url + "/")[2])
                for yol in ("/../gizli.txt", "/%2e%2e/gizli.txt", "/..%2fgizli.txt"):
                    status, _, body = get(url + yol)
                    self.assertNotIn("gizli", body if status == 200 else "", yol)
            finally:
                server.shutdown(); server.server_close()

    def test_binds_to_localhost_unless_asked(self):
        server = sunucu.create_server(directory=KOK, port=0)
        try:
            self.assertEqual(server.server_address[0], "127.0.0.1")
        finally:
            server.server_close()


class HelpersTests(unittest.TestCase):
    def test_can_literal_escapes_everything_suspicious(self):
        self.assertEqual(sunucu.can_literal('a"b\n'), '"a\\x22b\\x0a"')
        self.assertEqual(sunucu.can_literal("ğ"), '"\\u011f"')
        self.assertEqual(sunucu.can_literal("😀"), '"\\U0001f600"')

    def test_parse_response(self):
        self.assertEqual(sunucu.parse_response("DURUM 404\n<p>yok</p>"), (404, "text/html; charset=utf-8", "<p>yok</p>"))
        self.assertEqual(sunucu.parse_response('{"a": 1}')[1], "application/json; charset=utf-8")
        self.assertEqual(sunucu.parse_response("düz")[1], "text/plain; charset=utf-8")

    def test_web_library_matches_on_both_engines(self):
        import subprocess, sys
        kaynak = ('içe_aktar "std/web.can"\nyazdır(html_kacis("<a href=\\"x\\">&</a>"))\nyazdır(baglanti("/a?b=1&c=2", "git"))\n'
                  'yazdır(sorgu_al("ad=Can+K&yas=15&q=a%20b%21", "q"))\nyazdır(sorgu_al("a=1", "yok") == "")\n')
        cikti = []
        for motor in ("interp", "vm"):
            with tempfile.TemporaryDirectory() as d:
                yol = Path(d) / "p.can"
                yol.write_text(kaynak, encoding="utf-8")
                r = subprocess.run([sys.executable, "-m", "can", str(yol), "--engine", motor], cwd=KOK, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.returncode, 0, r.stderr)
                cikti.append(r.stdout)
        self.assertEqual(cikti[0], cikti[1])
        self.assertEqual(cikti[0].splitlines()[0], "&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;")
        self.assertEqual(cikti[0].splitlines()[2], "a b!")


if __name__ == "__main__":
    unittest.main()
