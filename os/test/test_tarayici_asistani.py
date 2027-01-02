"""python3 -B test/test_tarayici_asistani.py : sahte modelle uctan uca"""
import http.server, json, os, sys, threading, unittest, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/opt/can-asistan"))
import tarayici_asistani as t


class Model(http.server.BaseHTTPRequestHandler):
    istekler = []
    def log_message(self, *_): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(json.dumps({"default_generation_settings": {"n_ctx": 2048}}).encode())
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); Model.istekler.append(b); self.send_response(200); self.end_headers()
        for p in ("Mer", "haba"): self.wfile.write(f'data: {json.dumps({"choices": [{"delta": {"content": p}}]})}\n\n'.encode())
        self.wfile.write(b"data: [DONE]\n\n")


class Deneme(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        for s in (http.server.ThreadingHTTPServer(("127.0.0.1", 8080), Model), t.Sunucu()): threading.Thread(target=s.serve_forever, daemon=True).start()
        t.OYUN = "/yok"

    def sor(self, q, bas=0, origin="http://localhost:8099"):
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/sor", json.dumps({"q": q, "bas": bas}).encode(), {"Origin": origin, "Host": "localhost:8099"}))
        return [json.loads(x) for x in r.read().decode().splitlines()]

    def test_secim(self):
        c = self.sor("<selection>Hello &amp; world</selection>\n\n[cevir]")
        self.assertEqual("".join(x.get("yazi", "") for x in c).strip(), "Merhaba"); self.assertIn("bitti", c[-1])
        self.assertEqual(Model.istekler[-1]["messages"][1]["content"], "Hello & world")

    def test_uzun_ceviri_devam(self):
        c = self.sor("<selection>" + "\n".join(["kelime " * 100] * 20) + "</selection>[cevir]"); self.assertIn({"devam": 4}, c)

    def test_baska_site(self):
        with self.assertRaises(urllib.error.HTTPError): self.sor("x", origin="https://kotu.example")

    def test_yerel_adres(self):
        for u in ("http://127.0.0.1:8080/", "http://192.168.1.1/", "file:///etc/passwd", "http://[::1]/"): self.assertFalse(t.genel_adres(u), u)
        self.assertIn("hata", self.sor("[ozetle] <pageUrl>http://192.168.1.1/</pageUrl>")[-1])

    def test_metin(self):
        m = t.Metin(); m.feed("<title>B</title><nav>menü</nav><script>x</script><article><p>" + "yazı " * 120 + "</p></article><p>dış</p>"); b, y = m.sonuc()
        self.assertEqual(b, "B"); self.assertNotIn("menü", y); self.assertNotIn("dış", y)

    def test_oyun(self):
        t.OYUN = "/etc/passwd"
        try: self.assertIn("Oyun", self.sor("merhaba")[-1]["hata"])
        finally: t.OYUN = "/yok"


if __name__ == "__main__": unittest.main()
