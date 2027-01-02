import json, os, struct, sys, tempfile, time, unittest, subprocess
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "overlay", "opt", "can-asistan"))
import donanim, kod, modelindir, motor, hashlib

CAN = os.environ.get("CAN_KOK", "/tmp/can218/CAN_2.18.0")


def s(x): b = x.encode(); return struct.pack("<Q", len(b)) + b
def kv_u32(k, v): return s(k) + struct.pack("<II", 4, v)
def gguf(path, arch="qwen2", L=28, emb=3584, heads=28, kvh=4, ctx=32768, pad_mb=0):
    body = s("general.architecture").__add__(struct.pack("<I", 8) + s(arch))
    body += s("general.name") + struct.pack("<I", 8) + s("x")
    for k, v in (("block_count", L), ("embedding_length", emb), ("attention.head_count", heads), ("attention.head_count_kv", kvh), ("context_length", ctx)):
        body += kv_u32(f"{arch}.{k}", v)
    with open(path, "wb") as f:
        f.write(b"GGUF" + struct.pack("<IQQ", 3, 0, 7) + body)
        if pad_mb: f.seek(pad_mb * donanim.MB - 1); f.write(b"\0")


def M(size_gb, **kw):
    d = dict(layers=28, emb=3584, heads=28, kv_heads=4, ctx_train=32768, size_mb=size_gb * 1024, arch="qwen2"); d.update(kw); return d
def G(free_gb, name="gpu"): return {"name": name, "total_mb": int(free_gb * 1024), "free_mb": int(free_gb * 1024), "kind": "nvidia"}


class Donanim(unittest.TestCase):
    def test_gguf_basligi(self):
        with tempfile.TemporaryDirectory() as d:
            p = d + "/m.gguf"; gguf(p, pad_mb=5)
            m = donanim.read_gguf(p)
            self.assertEqual((m["layers"], m["emb"], m["heads"], m["kv_heads"], m["arch"]), (28, 3584, 28, 4, "qwen2"))
            self.assertAlmostEqual(m["size_mb"], 5, delta=0.1)
            open(d + "/bos.gguf", "wb").write(b"nope"); self.assertIsNone(donanim.read_gguf(d + "/bos.gguf"))
    def test_nvidia_smi(self):
        self.assertEqual(donanim.parse_nvidia_smi("NVIDIA GeForce GTX 1650, 4096, 3800\nRTX 3090, 24576, 24000\n")[1]["free_mb"], 24000)
    def test_gpu_yok_cpu(self):
        p = donanim.plan(M(4.4), [], 8000, 8)
        self.assertEqual(p["ngl"], 0); self.assertFalse(p["full_gpu"]); self.assertTrue(p["ok"]); self.assertLessEqual(p["ctx"], 2048)
    def test_4gb_kart_7b_tam_sigmaz(self):
        p = donanim.plan(M(4.4), [G(3.8)], 16000, 8)
        self.assertFalse(p["full_gpu"]); self.assertGreater(p["ngl"], 10); self.assertLess(p["ngl"], 28)
        self.assertLessEqual(p["gpu_mb_est"], 3.8 * 1024)
    def test_24gb_kart_tam_ve_buyuk_baglam(self):
        p = donanim.plan(M(4.4), [G(24)], 16000, 8, ctx_pref=8192)
        self.assertTrue(p["full_gpu"]); self.assertEqual(p["ngl"], 99); self.assertEqual(p["ctx"], 8192); self.assertEqual(p["threads"], 2)
    def test_8gb_kart_7b_tam(self):
        p = donanim.plan(M(4.4), [G(7.5)], 16000, 8)
        self.assertTrue(p["full_gpu"]); self.assertEqual(p["ctx"], 4096)
    def test_kv_sikistirma_yariya_indirir(self):
        m = M(3.8, layers=32, emb=4096, heads=32, kv_heads=32, ctx_train=4096)   # eski tip model, GQA yok
        a = donanim.kv_mb_per_token_layer(m, "f16") * 32 * 4096; b = donanim.kv_mb_per_token_layer(m, "q8_0") * 32 * 4096
        self.assertAlmostEqual(a, 2048, delta=1); self.assertAlmostEqual(b / a, 34 / 64, delta=0.01)
    def test_ram_yetersiz_uyarir(self):
        p = donanim.plan(M(4.4), [], 3000, 8)
        self.assertFalse(p["ok"]); self.assertEqual(p["ctx"], 1024); self.assertTrue(any("UYARI" in n for n in p["notes"]))
    def test_iki_kart_ts(self):
        p = donanim.plan(M(19.9, layers=64, emb=5120, heads=40, kv_heads=8), [G(12), G(12)], 32000, 16)
        self.assertEqual(len(p["ts"]), 2)
    def test_server_args_ve_yedek_planlar(self):
        p = donanim.plan(M(4.4), [G(7.5)], 16000, 8)
        a = donanim.attempts("/x/srv", "/m.gguf", 8765, p)
        self.assertEqual(len(a), 3)
        self.assertIn("--cache-type-k", a[0][1]); self.assertNotIn("--cache-type-k", a[1][1])
        self.assertEqual(a[2][1][a[2][1].index("-ngl") + 1], "0")
        self.assertIn("127.0.0.1", a[0][1])
    def test_en_uygun_oncelik(self):
        with tempfile.TemporaryDirectory() as d:
            a, b, c = d + "/kucuk.gguf", d + "/buyuk.gguf", d + "/can_macro_7b_q4.gguf"
            gguf(a, pad_mb=1); gguf(b, pad_mb=3000)
            self.assertEqual(donanim.en_uygun([a, b], [], 16000, 8), b)          # ikisi de RAM'e sigar: buyuk
            self.assertEqual(donanim.en_uygun([a, b], [], 2000, 8), a)           # RAM az: kucuk
            gguf(c, pad_mb=2); self.assertEqual(donanim.en_uygun([a, b, c], [], 16000, 8), c)   # kullanicinin kendi modeli


class Kod(unittest.TestCase):
    def test_kodlar(self):
        self.assertEqual(kod.kodlar("a\n```can\nyaz(1)\n```\nb"), ["yaz(1)"])
        self.assertEqual(kod.kodlar("kod yok"), [])
    @unittest.skipUnless(os.path.isdir(CAN), "CAN kaynagi yok")
    def test_dogrula(self):
        self.assertIsNone(kod.dogrula("yaz(1+2)", kok=CAN)); self.assertIn("Değer bekleniyordu", kod.dogrula("yaz(1+", kok=CAN))
    def test_kaydet_ustune_yazmaz(self):
        with tempfile.TemporaryDirectory() as d:
            a = kod.kaydet("x", "p", d); b = kod.kaydet("y", "p", d)
            self.assertNotEqual(a, b); self.assertEqual(open(a).read(), "x\n")
    @unittest.skipUnless(os.path.isdir(CAN), "CAN kaynagi yok")
    def test_calistir(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(kod.calistir(kod.kaydet("yaz(1+2)", "t", d), kok=CAN), "3")
    def test_dongu_hatayi_modele_geri_verir(self):
        cevaplar = iter(["```can\nyaz(1+\n```", "```can\nyaz(1+2)\n```"]); gorulen = []
        def sor(ms): gorulen.append(ms[-1]["content"]); return next(cevaplar)
        r = kod.yaz_dongusu(sor, "topla", dogrulayici=lambda k: "hata!" if k.endswith("1+") else None)
        self.assertTrue(r["tamam"]); self.assertEqual(r["deneme"], 2); self.assertIn("hata!", gorulen[1])
    def test_dongu_vazgecer(self):
        r = kod.yaz_dongusu(lambda ms: "```\nbozuk\n```", "x", deneme=3, dogrulayici=lambda k: "hep hata")
        self.assertFalse(r["tamam"]); self.assertEqual(r["deneme"], 3)


class OrtakMotor(unittest.TestCase):
    """CAN AI motoru actiysa Asistan ikinci model yuklemez; bos kalan kayda da inanmaz."""
    def test_paylasim(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": d}):
            motor.ortak_yaz({"pid": os.getpid(), "model": "a.gguf", "plan": {"ctx": 2048, "ngl": 0}})
            with mock.patch.object(motor, "saglik", lambda p: p == 8080):
                self.assertIsNone(motor.ortak_oku("b.gguf"))
                m = motor.Motor(port=9, popen=None)
                self.assertEqual(m.baslat("a.gguf", [])["ctx"], 2048); self.assertEqual(m.port, 8080); self.assertTrue(m.calisiyor)
                m.kapat(); self.assertFalse(m.calisiyor)
            self.assertIsNone(motor.ortak_oku("a.gguf"))
            motor.ortak_sil(); self.assertFalse(os.path.exists(motor.ortak_yolu()))


FAKE = """
import http.server, json, sys
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b'{"status":"ok"}')
    def do_POST(self):
        n = int(self.headers['Content-Length']); b = json.loads(self.rfile.read(n))
        self.send_response(200); self.end_headers()
        if b.get('stream'):
            for p in ('Mer', 'haba'): self.wfile.write(('data: ' + json.dumps({'choices': [{'delta': {'content': p}}]}) + '\\n\\n').encode())
            self.wfile.write(b'data: [DONE]\\n\\n')
        else: self.wfile.write(json.dumps({'choices': [{'message': {'content': ' Merhaba '}}]}).encode())
http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
"""

class Motor(unittest.TestCase):
    def setUp(self):
        self.f = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False); self.f.write(FAKE); self.f.close()
        self.port = 18700 + os.getpid() % 200
    def tearDown(self): os.unlink(self.f.name)
    def denemeler(self, bad_first=False):
        ok = {"ngl": 0, "ctx": 1024}
        d = [(ok, [sys.executable, self.f.name, str(self.port)])]
        return ([({"ngl": 1, "ctx": 4096}, [sys.executable, "-c", "import sys; sys.exit(3)"])] if bad_first else []) + d
    def test_bosta_kapanir_ve_yeniden_acilir(self):
        m = motor.Motor(port=self.port, idle_s=1)
        try:
            self.assertIsNotNone(m.baslat("m", self.denemeler())); self.assertTrue(m.calisiyor)
            self.assertEqual(m.sor([{"role": "user", "content": "x"}]), "Merhaba")
            pid = m.proc.pid; deadline = time.time() + 15
            while m.calisiyor and time.time() < deadline: time.sleep(0.3)
            self.assertFalse(m.calisiyor, "bosta kapanmadi")
            self.assertIsNotNone(m.baslat("m", self.denemeler())); self.assertNotEqual(m.proc.pid, pid)
        finally: m.kapat()
    def test_mesgulken_kapanmaz(self):
        m = motor.Motor(port=self.port, idle_s=1)
        try:
            m.baslat("m", self.denemeler()); m.mesgul(True); time.sleep(7); self.assertTrue(m.calisiyor); m.mesgul(False)
        finally: m.kapat()
    def test_yedek_plana_duser(self):
        m = motor.Motor(port=self.port, idle_s=0)
        try: self.assertEqual(m.baslat("m", self.denemeler(bad_first=True))["ngl"], 0)
        finally: m.kapat()
    def test_hic_acilmazsa_none(self):
        m = motor.Motor(port=self.port, idle_s=0)
        try: self.assertIsNone(m.baslat("m", [({"ngl": 0, "ctx": 1}, [sys.executable, "-c", "pass"])]))
        finally: m.kapat()
    def test_son_hata_gorunur(self):
        m = motor.Motor(port=self.port, idle_s=0)
        try:
            kod_ = "import sys; sys.stderr.write('x\\nerror while loading shared libraries: libllama-server-impl.so\\n'); sys.exit(1)"
            self.assertIsNone(m.baslat("m", [({"ngl": 0, "ctx": 1}, [sys.executable, "-c", kod_])])); time.sleep(0.5)
            self.assertIn("libllama-server-impl.so", m.son_hata)
        finally: m.kapat()
    def test_akis(self):
        m = motor.Motor(port=self.port, idle_s=0); parcalar = []
        try: m.baslat("m", self.denemeler()); self.assertEqual(m.sor([{"role": "user", "content": "x"}], akis=parcalar.append), "Merhaba"); self.assertEqual(parcalar, ["Mer", "haba"])
        finally: m.kapat()

    def test_asistan_cokerse_model_kapanir(self):
        kod_ = (f"import sys, threading, time; sys.path.insert(0, {os.path.dirname(motor.__file__)!r}); import motor\n"
                f"m = motor.Motor(port={self.port}, idle_s=0)\n"
                f"t = threading.Thread(target=m.baslat, args=('m', [({{'ngl': 0, 'ctx': 1}}, [sys.executable, {self.f.name!r}, '{self.port}'])])); t.start(); t.join()\n"
                "time.sleep(1); print(m.proc.pid if m.calisiyor else 0, flush=True); time.sleep(60)")
        p = subprocess.Popen([sys.executable, "-c", kod_], stdout=subprocess.PIPE, text=True)
        pid = int(p.stdout.readline()); self.assertTrue(pid)   # acan is parcacigi bitti, sunucu yasiyor
        p.kill(); p.wait(); p.stdout.close(); time.sleep(1)
        self.assertFalse(os.path.exists(f"/proc/{pid}") and " Z " not in open(f"/proc/{pid}/stat").read())


class Sohbet(unittest.TestCase):
    def test_kirpma_seyrek_ve_sigar(self):
        with mock.patch.dict(sys.modules, {a: mock.MagicMock() for a in ("tkinter", "tkinter.filedialog")}):
            import can_asistan
        a = can_asistan.App.__new__(can_asistan.App); a.m = mock.Mock(plan={"ctx": 2048}); a.history = [{"role": "system", "content": "s" * 200}]
        bas = []
        for i in range(60):
            a.history.append({"role": "user", "content": f"{i} " + "x" * 100}); a.trim()
            self.assertEqual((a.history[0]["role"], a.history[1]["role"], a.history[-1]["content"][:2].strip()), ("system", "user", str(i)))
            self.assertLessEqual(sum(len(m["content"]) for m in a.history), 2896)
            bas.append(a.history[1]["content"]); a.history.append({"role": "assistant", "content": "y" * 150})
        self.assertLess(len(set(bas)), 12)   # basi nadiren degisir: model yalniz yeni mesaji okur


class Indir(unittest.TestCase):
    def mk(self, data, d):
        class R:
            def __init__(s, b, st): s.b, s.status = b, st
            def read(s, n): r, s.b = s.b[:n], s.b[n:]; return r
        got = []
        def opener(req, timeout=0):
            got.append(req.get_header("Range")); h = req.get_header("Range")
            return R(data[int(h[6:-1]):], 206) if h else R(data, 200)
        m = {"repo": "a/b", "dosya": "x.gguf", "boyut": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        return m, opener, got
    def test_indir_ve_dogrula(self):
        with tempfile.TemporaryDirectory() as d:
            m, op, _ = self.mk(b"abc" * 1000, d); y = modelindir.indir(m, d, opener=op); self.assertEqual(os.path.getsize(y), 3000)
    def test_devam_eder(self):
        with tempfile.TemporaryDirectory() as d:
            data = b"0123456789" * 500; m, op, got = self.mk(data, d)
            open(d + "/x.gguf.part", "wb").write(data[:1234]); y = modelindir.indir(m, d, opener=op)
            self.assertEqual(got, ["bytes=1234-"]); self.assertEqual(open(y, "rb").read(), data)
    def test_bozuk_dosya_silinir(self):
        with tempfile.TemporaryDirectory() as d:
            m, op, _ = self.mk(b"abc" * 100, d); m["sha256"] = "0" * 64
            with self.assertRaises(IOError): modelindir.indir(m, d, opener=op)
            self.assertEqual(os.listdir(d), [])
    def test_oner(self):
        kat = modelindir.katalog(os.path.join(os.path.dirname(__file__), "..", "overlay", "etc", "can-asistan", "modeller.json"))
        self.assertEqual(modelindir.oner(kat, [G(23.5)], 32000, 8, 99e9)["ad"], "En buyuk (32B)")
        self.assertEqual(modelindir.oner(kat, [], 3000, 8, 99e9)["ad"], "Kucuk (1.5B)")
        for gb, ram, ad in ((4, 16000, "Orta boy (4B)"), (8, 16000, "Orta (7B)"), (0, 8000, "Orta boy (4B)"), (0, 4000, "Kucuk (1.5B)")):
            g = [dict(G(gb), free_mb=300)] if gb else []                      # kart o an dolu olsa da oneri bilgisayarin kendisine gore
            self.assertEqual(modelindir.oner(kat, *modelindir.kapasite(g, ram), 8, 99e9)["ad"], ad)
        self.assertEqual(modelindir.oner(kat, [G(23.5)], 32000, 8, 2e9)["ad"], "Kucuk (1.5B)")   # disk dar
    def test_ozet_kaynaktan(self):
        import io
        m = {"repo": "a/b", "dosya": "x.gguf", "boyut": 5}
        ac = lambda q, timeout: io.BytesIO(json.dumps([{"path": "x.gguf", "size": boy, "lfs": {"oid": "ab"}}]).encode())
        boy = 5; self.assertEqual(modelindir.ozet(m, ac), "ab")
        boy = 6; self.assertRaises(IOError, modelindir.ozet, m, ac)
    def test_bellek_darken_erken_iner(self):
        s = motor.Sure(300)
        with mock.patch.object(donanim, "vram_dar", return_value=False):
            with mock.patch.object(donanim, "bellek_dar", return_value=True): self.assertEqual([s.doldu(10), s.doldu(31)], [False, True])
            with mock.patch.object(donanim, "bellek_dar", return_value=False): self.assertEqual([s.doldu(31), s.doldu(301)], [False, True])
        self.assertTrue(donanim.vram_dar([{"free_mb": 100, "total_mb": 4096}])); self.assertFalse(donanim.vram_dar([]))


class Yeni35(unittest.TestCase):
    def test_program_turu_ve_komut(self):
        self.assertEqual(kod.program_turu(kod.PENCERE_ORNEK), "pencere"); self.assertEqual(kod.program_turu('yazdır(web_al("x"))'), "ag")
        self.assertEqual(kod.program_turu('içe_aktar "std/yapay.can"\nyazdır(yapay_sor(a, b))'), "ag"); self.assertEqual(kod.program_turu("yazdır(1)"), "normal")
        self.assertEqual(kod.calistir_komutu("/p.can", "pencere")[-2:], ["pencere", "/p.can"])
        c = kod.calistir_komutu("/p.can", "ag"); self.assertEqual(c[c.index("--allow") + 1], "network.connect")
        self.assertNotIn("--allow", kod.calistir_komutu("/p.can", "normal"))
    @unittest.skipUnless(os.path.isdir(CAN), "CAN kaynagi yok")
    def test_kilavuz_kisa_ve_ilgili(self):
        k = kod.kilavuz("bir pencere ile sayaç yap", kok=CAN)
        self.assertLess(len(k), 4500); self.assertIn("arayuz", k); self.assertIn("pencere_dugme", k); self.assertIn("liste_ekle", k)
        self.assertNotIn("arayuz(durum", kod.kilavuz("asal sayıları listele", kok=CAN))
        self.assertIn("yapay_yerel", kod.kilavuz("yapay zeka ile sohbet eden program", kok=CAN))
        self.assertIsNone(kod.dogrula(kod.PENCERE_ORNEK, kok=CAN))
    def test_dongu_rehberi_sisteme_girer(self):
        gorulen = []
        def sor(ms): gorulen.append(ms[0]["content"]); return "```\nyaz\n```"
        kod.yaz_dongusu(sor, "x", deneme=1, dogrulayici=lambda k: None, rehber="REHBER-METNI")
        self.assertIn("REHBER-METNI", gorulen[0])
    def test_bos_port(self):
        import socket
        p = motor.bos_port(); self.assertGreater(p, 0)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); busy = s.getsockname()[1]; self.assertNotEqual(motor.bos_port(busy), busy)
    def test_kod_istegi_ayirt_eder(self):
        tk = mock.MagicMock(); sys.modules.update({"tkinter": tk, "tkinter.filedialog": tk.filedialog, "tkinter.messagebox": tk.messagebox, "tkinter.scrolledtext": tk.scrolledtext})
        sys.modules.pop("can_asistan", None); import can_asistan as ca
        for yes in ("bana bir pencere ile sayaç programı yaz", "hesap makinesi yap", "asal sayıları bulan program yaz", "bir not uygulaması oluştur"):
            self.assertTrue(ca.KOD_ISTEGI.search(yes), yes)
        for no in ("bugün hava nasıl", "terminali aç", "merhaba nasılsın", "python nedir"):
            self.assertFalse(ca.KOD_ISTEGI.search(no), no)
    def test_akis_pencereye_yazilir(self):
        tk = mock.MagicMock(); sys.modules.update({"tkinter": tk, "tkinter.filedialog": tk.filedialog, "tkinter.messagebox": tk.messagebox, "tkinter.scrolledtext": tk.scrolledtext})
        sys.modules.pop("can_asistan", None); import can_asistan as ca
        root = mock.MagicMock(); root.after = lambda ms, f=None, *a: f() if f else None
        app = ca.App(root); app.m.kapat()
        app.hazirla = lambda: True
        app.kodmod.get = lambda: 0
        app.m = mock.MagicMock(plan={"ctx": 2048}); app.m.sor = lambda ms, n, akis=None: ([akis(p) for p in ("Mer", "haba")], "Merhaba")[1]
        app.ask("selam")
        yazilan = [c.args[1] for c in app.log.insert.call_args_list]
        self.assertIn("CAN: ", yazilan); self.assertIn("Mer", yazilan); self.assertIn("haba", yazilan)
        self.assertEqual(app.history[-1]["content"], "Merhaba")


class Arayuz(unittest.TestCase):
    """tkinter bu sandbox'ta yok: sahte tkinter ile modul iceri alinabiliyor ve App kurulabiliyor mu."""
    def test_import_ve_kurulum(self):
        tk = mock.MagicMock(); sys.modules.update({"tkinter": tk, "tkinter.filedialog": tk.filedialog, "tkinter.messagebox": tk.messagebox, "tkinter.scrolledtext": tk.scrolledtext})
        sys.modules.pop("can_asistan", None); import can_asistan
        a = can_asistan.App(mock.MagicMock()); a.m.kapat()
        self.assertEqual(a.history[0]["role"], "system")
        for i in range(30): a.history.append({"role": "user", "content": str(i) + "x" * 200})
        a.trim(); self.assertLess(len(a.history), 20); self.assertTrue(a.history[-1]["content"].startswith("29"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
