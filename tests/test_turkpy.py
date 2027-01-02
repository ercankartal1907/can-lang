"""Türkçe Python (2.18.8, decision 0133)."""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can import turkpy
from can.studio_core import tpy_calistir, tpy_mi

KOK = Path(__file__).resolve().parent.parent


def calis(kaynak):
    cikti = io.StringIO()
    eski = sys.stdout
    sys.stdout = cikti
    try:
        hata = io.StringIO()
        kod = turkpy.calistir(kaynak, "t.tpy", cikti=hata)
    finally:
        sys.stdout = eski
    return cikti.getvalue(), hata.getvalue(), kod


class CevirTest(unittest.TestCase):
    def test_keywords_and_builtins(self):
        c = turkpy.cevir('eğer doğru ve değil yanlış:\n    yazdır(uzunluk([1, 2]))\nyoksa:\n    geç\nyoksa_eğer x:\n    geç')
        self.assertEqual(c, 'if True and not False:\n    print(len([1, 2]))\nelse:\n    pass\nelif x:\n    pass')

    def test_strings_comments_untouched_and_lines_kept(self):
        k = '# eğer yorum\nyazdır("eğer ve yazdır")\nx = 1  # her\n'
        c = turkpy.cevir(k)
        self.assertEqual(c, '# eğer yorum\nprint("eğer ve yazdır")\nx = 1  # her\n')
        self.assertEqual(c.count("\n"), k.count("\n"))

    def test_user_names_not_translated(self):
        out, hata, kod = calis('liste = [3, 1]\nliste.sırala()\nyazdır(liste)\nfonksiyon ekle(a, b):\n    döndür a + b\nyazdır(ekle(1, 2))\n')
        self.assertEqual((out, hata, kod), ("[1, 3]\n3\n", "", 0))

    def test_methods_and_modules(self):
        out, _, kod = calis('içe_aktar matematik\nyazdır(matematik.kök(16))\nyazdır("a,b".böl(","))\n')
        self.assertEqual(out, "4.0\n['a', 'b']\n")
        self.assertEqual(kod, 0)

    def test_turkish_identifiers(self):
        out, _, _ = calis('çocuk_sayısı = 3\nyazdır(çocuk_sayısı * 2)\n')
        self.assertEqual(out, "6\n")

    def test_error_in_turkish_with_line(self):
        _, hata, kod = calis('x = 1\nyazdır(1 / 0)\n')
        self.assertEqual(kod, 1)
        self.assertIn("SıfıraBölmeHatası (satır 2)", hata)

    def test_syntax_error_reported(self):
        _, hata, kod = calis('eğer doğru\n    yazdır(1)\n')
        self.assertEqual(kod, 1)
        self.assertIn("SözdizimiHatası", hata)

    def test_example_runs(self):
        r = subprocess.run([sys.executable, "-m", "can", "py", str(KOK / "examples/turkce_python/ornek.tpy")],
                           capture_output=True, text=True, encoding="utf-8", cwd=KOK, env=dict(os.environ, PYTHONPATH=str(KOK)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Asallar: [2, 3, 5, 7", r.stdout)
        self.assertIn("Çıtır: miyav", r.stdout)

    def test_studio_helper(self):
        self.assertTrue(tpy_mi("/a/b.TPY"))
        self.assertFalse(tpy_mi(None))
        out, kod = tpy_calistir('yazdır("merhaba")\nx = girdi()\n')
        self.assertIn("merhaba", out)
        self.assertEqual(kod, 1)   # girdi() stdin kapalı: takılmaz, hata verir
        out, kod = tpy_calistir('iken doğru:\n    geç\n', zaman_asimi=1)
        self.assertEqual(kod, 1)
        self.assertIn("durduruldu", out)


if __name__ == "__main__":
    unittest.main()


class KutuphaneTest(unittest.TestCase):
    def test_listing_from_real_module(self):
        s = turkpy.kutuphane_listesi("math")
        self.assertIn("sqrt(", s)
        self.assertIn("Türkçe: kök", s)
        self.assertIn("Türkçe: —", s)          # karşılığı olmayan: uydurma çeviri yok
        self.assertIn("Özgün (İngilizce) adlar", s)

    def test_user_dictionary(self):
        with tempfile.TemporaryDirectory() as t:
            yol = os.path.join(t, "s.json")
            Path(yol).write_text('{"kosinüs": "cos"}', encoding="utf-8")
            os.environ["CAN_TURKPY_SOZLUK"] = yol
            try:
                out, _, kod = calis("içe_aktar matematik\nyazdır(matematik.kosinüs(0))\n")
                self.assertEqual((out, kod), ("1.0\n", 0))
                self.assertIn("Türkçe: kosinüs", turkpy.kutuphane_listesi("math"))
            finally:
                del os.environ["CAN_TURKPY_SOZLUK"]

    def test_cli_unknown_module(self):
        r = subprocess.run([sys.executable, "-m", "can", "py", "kutuphane", "yok_boyle_modul"], capture_output=True,
                           text=True, encoding="utf-8", cwd=KOK, env=dict(os.environ, PYTHONPATH=str(KOK)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("bulunamadı", r.stderr)


class TurkJsTest(unittest.TestCase):
    def test_js_translation_keeps_strings_comments_regex(self):
        from can import turkjs
        k = 'sabit r = /eğer/g; // eğer\nyazdır("eğer", `x ${doğru ve yanlış}`);\n'
        c = turkjs.js_cevir(k)
        self.assertEqual(c, 'const r = /eğer/g; // eğer\nconsole.log("eğer", `x ${true && false}`);\n')
        self.assertEqual(c.count("\n"), k.count("\n"))

    def test_js_user_names_protected(self):
        from can import turkjs
        c = turkjs.js_cevir("sabit konsol = 1;\nfonksiyon ekle(harita) { döndür harita; }\nyazdır(ekle(konsol));")
        self.assertIn("const konsol = 1;", c)
        self.assertIn("function ekle(harita)", c)
        self.assertIn("ekle(konsol)", c)

    def test_js_runs_with_node(self):
        import shutil
        if not shutil.which("node"):
            self.skipTest("node yok")
        from can import turkjs
        out, kod = turkjs.js_calistir('sabit a = [3, 1];\na.ekle(2);\na.sırala();\nyazdır(a.birleştir("-"));')
        self.assertEqual((out, kod), ("1-2-3\n", 0))
        out, kod = turkjs.js_calistir('fırlat yeni Hata("kötü");')
        self.assertEqual(kod, 1)
        self.assertTrue(out.startswith("HATA:"))

    def test_threejs_names(self):
        from can import turkjs
        c = turkjs.js_cevir("sabit s = yeni THREE.Sahne();\nsabit k = yeni THREE.KutuGeometri(1, 1, 1);\ns.sahneye_ekle(k);\nk.dönüş.ayarla(0, 1, 0);")
        self.assertIn("THREE.Scene()", c)
        self.assertIn("THREE.BoxGeometry(1, 1, 1)", c)
        self.assertIn("s.add(k)", c)
        self.assertIn("k.rotation.set(0, 1, 0)", c)

    def test_html(self):
        from can import turkjs
        h = turkjs.html_cevir('<kutu sınıf="a" tıklanınca="yazdır(1)"><başlık1>Merhaba</başlık1></kutu>\n<biçim>gövde { renk: kırmızı; }</biçim>')
        self.assertIn('<div class="a" onclick="console.log(1)"><h1>Merhaba</h1></div>', h)
        self.assertIn("body { color: red; }", h)

    def test_studio_helpers(self):
        from can.studio_core import tur_calistir, tur_dil
        self.assertEqual([tur_dil(x) for x in ("a.tpy", "a.TJS", "a.thtml", "a.can", None)], ["py", "js", "html", None, None])
        with tempfile.TemporaryDirectory() as t:
            out, kod, ac = tur_calistir("html", "<paragraf>x</paragraf>", t, "s")
            self.assertEqual(kod, 0)
            self.assertEqual(Path(ac).read_text(encoding="utf-8"), "<p>x</p>")


class TurkCTest(unittest.TestCase):
    def test_cpp_translation_and_protection(self):
        from can import turkc
        k = '#içer <iostream>\ntam ana() {\n  tam ekle_sona = 1; // eğer\n  çıktı << "eğer" << ekle_sona;\n  döndür 0;\n}\n'
        c = turkc.cevir(k, "cpp")
        self.assertEqual(c, '#include <iostream>\nint main() {\n  int ekle_sona = 1; // eğer\n  cout << "eğer" << ekle_sona;\n  return 0;\n}\n')
        self.assertEqual(c.count("\n"), k.count("\n"))

    def test_rust_macros_types_and_lifetime(self):
        from can import turkc
        c = turkc.cevir("fonksiyon f<'a>(x: &'a metin_dilimi) -> tam32 {\n  yazdır!(\"{}\", x);\n  döndür 1;\n}\nfonksiyon ana() {}\n", "rust")
        self.assertIn("fn f<'a>(x: &'a str) -> i32", c)
        self.assertIn('println!("{}", x);', c)
        self.assertIn("fn main()", c)

    def test_cs_foreach_vs_for(self):
        from can import turkc
        c = turkc.cevir("her (tam x içinde v) {}\nher (tam i = 0; i < 3; i++) {}\nKonsol.SatırYaz(1);", "cs")
        self.assertIn("foreach (int x in v)", c)
        self.assertIn("for (int i = 0;", c)
        self.assertIn("Console.WriteLine(1);", c)

    def test_cs_user_method_not_translated(self):
        from can import turkc
        c = turkc.cevir("statik tam Topla(tam a) { döndür a; }\nTopla(1);", "cs")
        self.assertIn("static int Topla(int a)", c)
        self.assertIn("Topla(1);", c)

    def test_cpp_runs_with_gpp(self):
        import shutil
        if not shutil.which("g++"):
            self.skipTest("g++ yok")
        from can import turkc
        out, kod = turkc.calistir('#içer <iostream>\ntam ana() { std::çıktı << "merhaba" << std::satır_sonu; döndür 0; }\n', "cpp")
        self.assertEqual((out, kod), ("merhaba\n", 0))
        out, kod = turkc.calistir("tam ana() {\n  tam x = ;\n}\n", "cpp")
        self.assertEqual(kod, 1)
        self.assertIn("program:2", out)   # satır numarası korunur

    def test_rust_runs_with_rustc(self):
        import shutil
        if not shutil.which("rustc"):
            self.skipTest("rustc yok")
        from can import turkc
        out, kod = turkc.calistir('fonksiyon ana() { yazdır!("selam {}", 1 + 2); }\n', "rust")
        self.assertEqual((out, kod), ("selam 3\n", 0))

    def test_missing_compiler_hint(self):
        from unittest import mock
        from can import turkc
        with mock.patch("shutil.which", return_value=None):
            out, kod = turkc.calistir("x", "cs")
        self.assertEqual(kod, 1)
        self.assertIn("dotnet", out)

    def test_studio_languages(self):
        from can.studio_core import tur_dil
        self.assertEqual([tur_dil(x) for x in ("a.tcpp", "a.trs", "a.tcs")], ["cpp", "rust", "cs"])


class UygulamaTest(unittest.TestCase):
    def test_kwargs_do_not_shadow_builtins(self):
        out, hata, kod = calis('yazdır(metin(5), uzunluk("ab"), sözlük(a=1))\nyazdır(1, 2, ayırıcı="-")\n')
        self.assertEqual((out, kod), ("5 2 {'a': 1}\n1-2\n", 0))

    def test_kwarg_mapping(self):
        c = turkpy.cevir('Düğme(p, metin="x", komut=f, boşluk_x=3)')
        self.assertEqual(c, 'Düğme(p, text="x", command=f, padx=3)')

    def test_turkweb_without_server(self):
        from can.turkweb import Json, Uygulama
        u = Uygulama("t")

        @u.sayfa("/")
        def ana(istek):
            return f"<kutu>{istek.parametre('ad', 'x')}</kutu>"

        @u.sayfa("/j")
        def j(istek):
            return Json({"a": "ç"})

        @u.sayfa("/h")
        def h(istek):
            return 1 / 0

        d, tur, v = u.yanıt_ver("GET", "/", {"ad": ["Çino"]})
        self.assertEqual((d, v.decode()), (200, "<div>Çino</div>"))
        self.assertEqual(u.yanıt_ver("GET", "/j")[2].decode(), '{"a": "ç"}')
        self.assertEqual(u.yanıt_ver("GET", "/yok")[0], 404)
        d, _, v = u.yanıt_ver("GET", "/h")
        self.assertEqual(d, 500)
        self.assertIn("ZeroDivisionError", v.decode())

    def test_turkweb_real_server(self):
        import urllib.request
        from can.turkweb import Uygulama
        u = Uygulama("t")

        @u.sayfa("/", yöntemler=("GET",))
        def ana(istek):
            return "<paragraf>selam</paragraf>"

        port = u.arka_planda_başlat(0)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                self.assertEqual(r.read().decode(), "<p>selam</p>")
        finally:
            u.durdur()

    def test_web_example_with_turkish_python(self):
        k = (KOK / "examples/turkce_uygulama/web.tpy").read_text(encoding="utf-8").replace("uygulama.çalıştır(8000)", "")
        k += '\nd, t, v = uygulama.yanıt_ver("GET", "/", {"ad": ["Çino"]})\nyazdır(d, "Merhaba Çino!" içinde v.decode())\n'
        out, hata, kod = calis(k)
        self.assertEqual((out, kod), ("200 True\n", 0), hata)

    def test_form_with_fake_tkinter(self):
        import types
        calls = []

        class W:
            def __init__(self, *a, **k):
                calls.append(("init", type(self).__name__, k))
            def __getattr__(self, n):
                return lambda *a, **k: calls.append((n, a, k))
        fake = types.ModuleType("tkinter")
        for n in ("Tk", "Frame", "Label", "Button", "Entry", "Text", "Listbox", "Checkbutton", "Canvas"):
            setattr(fake, n, type(n, (W,), {}))
        fake.BooleanVar = lambda: types.SimpleNamespace(get=lambda: True)
        fake.filedialog = types.ModuleType("tkinter.filedialog")
        fake.messagebox = types.ModuleType("tkinter.messagebox")
        fake.ttk = types.ModuleType("tkinter.ttk")
        eski = {k: sys.modules.get(k) for k in ("tkinter", "tkinter.filedialog", "tkinter.messagebox", "tkinter.ttk", "can.turkform")}
        sys.modules.update({"tkinter": fake, "tkinter.filedialog": fake.filedialog, "tkinter.messagebox": fake.messagebox, "tkinter.ttk": fake.ttk})
        sys.modules.pop("can.turkform", None)
        try:
            import can.turkform as tf
            p = tf.Pencere("Deneme", 100, 50)
            tf.Düğme(p, "Tamam", komut=lambda: None).yerleştir(yan="sol", doldur="x")
            self.assertTrue(any(c[0] == "title" and c[1] == ("Deneme",) for c in calls))
            self.assertTrue(any(c[0] == "pack" and c[2]["side"] == "left" and c[2]["fill"] == "x" for c in calls))
            self.assertTrue(any(c[0] == "init" and c[2].get("text") == "Tamam" for c in calls))
        finally:
            for k, v in eski.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def test_js_library_listing(self):
        import shutil
        if not shutil.which("node"):
            self.skipTest("node yok")
        from can import turkjs
        s = turkjs.js_kutuphane_listesi("path")
        self.assertIn("join(", s)
        self.assertIn("Türkçe: birleştir", s)
        self.assertIn("Özgün (İngilizce) adlar", s)
        self.assertIn("HATA", turkjs.js_kutuphane_listesi("yok_boyle_paket_123"))

    def test_studio_background_launch_stops(self):
        from can.studio_core import tpy_baslat, tpy_durdur
        cikti, kod, _ = tpy_baslat('içe_aktar zaman\n# can.turkweb\nyazdır("başladı", yıkama=1) if False else yazdır("başladı")\nzaman.uyu(30)\n', bekleme=1.0)
        self.assertIn("başladı", cikti)
        self.assertIn("çalışıyor", cikti)
        tpy_durdur()


class KutuphaneListeTest(unittest.TestCase):
    def test_cpp_header_listing(self):
        from can import turkkut
        with tempfile.TemporaryDirectory() as t:
            h = os.path.join(t, "demo.h")
            Path(h).write_text('// Iki sayiyi toplar\nint topla(int a, int b);\n// Bir nokta\nstruct Nokta {\n  int x;\n  void ekle_sona(int v);\n};\n'
                               'static int ic() { int y = f(1); return y; }\n', encoding="utf-8")
            s = turkkut.cpp_listesi(h)
        self.assertIn("topla(int a, int b)  [işlev]  Türkçe: —  Iki sayiyi toplar", s)
        self.assertIn("Nokta  [sınıf]", s)
        self.assertIn("ekle_sona(int v)", s)
        self.assertNotIn("f(1)", s)          # işlev gövdesindeki çağrılar liste değildir
        self.assertIn("yaklaşık", s)

    def test_cpp_stdlib_vector(self):
        import shutil
        if not shutil.which("g++"):
            self.skipTest("g++ yok")
        from can import turkkut
        s = turkkut.cpp_listesi("vector")
        self.assertIn("Türkçe: vektör", s)
        self.assertIn("begin()", s)

    def test_cpp_missing_header(self):
        from can import turkkut
        self.assertTrue(turkkut.cpp_listesi("yok_boyle_baslik.h").startswith("HATA"))

    def test_rust_crate_listing(self):
        from can import turkkut
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "src"))
            Path(t, "src", "lib.rs").write_text(
                "//! Crate\n/// Iki sayiyi toplar.\npub fn topla(a: i32, b: i32) -> i32 { a + b }\n"
                "pub(crate) fn gizli() {}\nfn ozel() {}\n/// Nokta.\npub struct Nokta;\n", encoding="utf-8")
            s = turkkut.rust_listesi(t)
        self.assertIn("topla(a: i32, b: i32) -> i32  [işlev]  Türkçe: —  Iki sayiyi toplar.", s)
        self.assertIn("Nokta  [yapı]", s)
        self.assertNotIn("gizli", s)
        self.assertNotIn("ozel", s)

    def test_cs_xml_listing(self):
        from can import turkkut
        with tempfile.TemporaryDirectory() as t:
            x = os.path.join(t, "Demo.xml")
            Path(x).write_text('<doc><members><member name="T:Demo.Hesap"><summary>Basit.</summary></member>'
                               '<member name="M:Demo.Hesap.Ekle(System.Int32)"><summary>Iki\n sayi.</summary></member></members></doc>', encoding="utf-8")
            s = turkkut.cs_listesi(x)
        self.assertIn("Demo.Hesap  [tür]", s)
        self.assertIn("Demo.Hesap.Ekle", s)
        self.assertIn("Iki sayi.", s)

    def test_cli_unknown(self):
        r = subprocess.run([sys.executable, "-m", "can", "rust", "kutuphane", "yok_crate_xyz"], capture_output=True, text=True,
                           encoding="utf-8", cwd=KOK, env=dict(os.environ, PYTHONPATH=str(KOK)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("kur", r.stderr)


def _sahte_tkinter():
    import types

    class W:
        def __init__(self, *a, **k):
            self.çağrılar = []

        def __getattr__(self, n):
            return lambda *a, **k: None
    fake = types.ModuleType("tkinter")
    for n in ("Tk", "Frame", "Label", "Button", "Entry", "Text", "Listbox", "Checkbutton", "Canvas"):
        setattr(fake, n, type(n, (W,), {}))
    fake.BooleanVar = lambda: types.SimpleNamespace(get=lambda: True)
    fake.filedialog = types.ModuleType("tkinter.filedialog")
    fake.messagebox = types.ModuleType("tkinter.messagebox")
    fake.ttk = types.ModuleType("tkinter.ttk")
    return fake


class _SahteTk:
    def __enter__(self):
        f = _sahte_tkinter()
        self.eski = {k: sys.modules.get(k) for k in ("tkinter", "tkinter.filedialog", "tkinter.messagebox", "tkinter.ttk", "can.turkform")}
        sys.modules.update({"tkinter": f, "tkinter.filedialog": f.filedialog, "tkinter.messagebox": f.messagebox, "tkinter.ttk": f.ttk})
        sys.modules.pop("can.turkform", None)
        return f

    def __exit__(self, *a):
        for k, v in self.eski.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class FormOrnekTest(unittest.TestCase):
    """Çevrilen örnek gerçekten çalışmalı: argüman adları turkform imzalarıyla uyuşmalı (2.18.12'de uyuşmuyordu)."""

    def test_form_example_runs_translated(self):
        k = (KOK / "examples/turkce_uygulama/form.tpy").read_text(encoding="utf-8")
        with _SahteTk():
            out, hata, kod = calis(k)
        self.assertEqual((kod, hata), (0, ""))

    def test_english_kwargs_also_accepted(self):
        with _SahteTk():
            import can.turkform as tf
            p = tf.Pencere("x")
            tf.Düğme(p, text="a", command=lambda: None).yerleştir(side="left", fill="x", expand=True)
            tf.Düğme(p, metin="a", komut=lambda: None).ızgara(row=1, column=2)

    def test_form_kwargs_not_translated_but_builtin_ones_are(self):
        k = 'şuradan can.turkform içe_aktar Düğme\nDüğme(p, metin="x", komut=f, doldur="x")\nyazdır(1, 2, ayırıcı="-")\n'
        c = turkpy.cevir(k)
        self.assertIn('Düğme(p, metin="x", komut=f, doldur="x")', c)
        self.assertIn('print(1, 2, sep="-")', c)

    def test_web_params_are_escaped(self):
        from can.turkweb import Uygulama
        u = Uygulama("t")

        @u.sayfa("/")
        def ana(istek):
            return f"<paragraf>{istek.parametre('ad')}</paragraf><kutu>{istek.form('f')}</kutu>"

        d, _, v = u.yanıt_ver("GET", "/", {"ad": ["<b>x</b>&"]}, {"f": ['"><script>1</script>']})
        t = v.decode()
        self.assertNotIn("<b>", t)
        self.assertNotIn("<script>", t)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;&amp;", t)

        @u.sayfa("/ham")
        def ham(istek):
            return Json({"v": istek.ham_parametre("ad")})
        from can.turkweb import Json
        self.assertEqual(u.yanıt_ver("GET", "/ham", {"ad": ["<b>"]})[2].decode(), '{"v": "<b>"}')
