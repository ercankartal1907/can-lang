"""python3 -B test/test_telefon.py"""
import http.client, importlib.machinery, importlib.util, json, os, tempfile, threading, unittest, urllib.parse
Y = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/usr/local/bin/canos-telefon")
l = importlib.machinery.SourceFileLoader("telefon", Y); t = importlib.util.module_from_spec(importlib.util.spec_from_loader("telefon", l)); l.exec_module(t)


class Telefon(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.olay = []; self.k = t.Kopru(self.d.name + "/g", lambda *a: self.olay.append(a)); self.s = t.sunucu(self.k, "127.0.0.1"); threading.Thread(target=self.s.serve_forever, daemon=True).start()
    def tearDown(self): self.s.shutdown(); self.s.server_close(); self.d.cleanup()

    def iste(self, m, y, b=None, g=None):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port); c.request(m, f"/{t.GIZLI if g is None else g}/{y}", b); r = c.getresponse(); return r.status, r.read()

    def test_gizli_adres_sart(self):
        for m, y in (("GET", ""), ("GET", "liste"), ("PUT", "dosya?ad=x"), ("POST", "yazi")): self.assertEqual(self.iste(m, y, b"a" if m != "GET" else None, "yanlis")[0], 404)
        self.assertEqual(self.olay, []); self.assertFalse(os.path.exists(self.k.klasor))

    def test_dosya_gelir_ustune_yazmaz_disari_cikmaz(self):
        for b in (b"bir", b"iki"): self.assertEqual(self.iste("PUT", "dosya?ad=" + urllib.parse.quote("fotoğraf 1.jpg"), b)[0], 200)
        self.iste("PUT", "dosya?ad=" + urllib.parse.quote("../../../.bashrc"), b"x"); self.assertEqual(sorted(os.listdir(self.k.klasor)), ["bashrc", "fotoğraf 1 (2).jpg", "fotoğraf 1.jpg"])
        self.assertEqual(open(self.k.klasor + "/fotoğraf 1.jpg").read(), "bir"); self.assertEqual(os.stat(self.k.klasor + "/bashrc").st_mode & 0o111, 0)

    def test_yarim_kalan_dosya_birakmaz(self):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port); c.putrequest("PUT", f"/{t.GIZLI}/dosya?ad=y"); c.putheader("Content-Length", "1000"); c.endheaders(b"az"); c.sock.shutdown(1); c.sock.recv(100); c.close(); self.assertEqual(os.listdir(self.k.klasor), [])

    def test_yalniz_secilen_dosya_gider(self):
        p = self.d.name + "/gönder.txt"; open(p, "w").write("selam"); self.k.dosyalar.append(p); self.k.yazi = "<b>"
        self.assertEqual(json.loads(self.iste("GET", "liste")[1]), {"dosyalar": [[0, "gönder.txt", 5]], "yazi": "<b>"}); self.assertEqual(self.iste("GET", "al/0")[1], b"selam")
        for y in ("al/1", "al/../../etc/passwd", "al/-1", "../etc/passwd"): self.assertEqual(self.iste("GET", y)[0], 404)

    def test_yazi(self): self.iste("POST", "yazi", "merhaba ç".encode()); self.assertIn(("yazi", "merhaba ç"), self.olay)


if __name__ == "__main__": unittest.main()
