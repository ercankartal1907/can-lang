"""Studio penceresi: tkinter olmayan ortamda SAHTE tkinter ile kurulum ve işlevlerin duman testi (2.18.4, decision 0130).
Gerçek pencere çizimi denenmez; yalnızca kodun çalıştığı, hata satırı/renklendirme/kütüphane ekleme çağrılarının doğru gittiği sınanır."""
import sys, types, unittest
from unittest import mock


class SahteMetin:
    def __init__(self, *a, **k):
        self.metin, self.etiketler, self.imlec = "", [], "1.0"

    def get(self, bas, son):
        return self.metin

    def insert(self, yer, m, *a):
        self.metin = m if yer == "1.0" else self.metin + m

    def delete(self, *a):
        self.metin = ""

    def tag_add(self, ad, bas, son):
        self.etiketler.append((ad, bas, son))

    def tag_remove(self, *a):
        self.etiketler = [e for e in self.etiketler if e[0] != a[0]]

    def index(self, ad):
        return "1.0"

    def __getattr__(self, ad):
        return lambda *a, **k: None


class SahteListe:
    def __init__(self):
        self.satirlar, self.secim = [], ()

    def delete(self, *a):
        self.satirlar = []

    def insert(self, yer, m):
        self.satirlar.append(m)

    def curselection(self):
        return self.secim


class SahteGiris:
    def __init__(self, m=""):
        self.m = m

    def get(self):
        return self.m

    def __getattr__(self, ad):
        return lambda *a, **k: None


def studio_yukle():
    tk = mock.MagicMock()
    tk.Entry = lambda *a, **k: SahteGiris()
    for ad in ("tkinter", "tkinter.filedialog", "tkinter.messagebox", "tkinter.simpledialog"):
        sys.modules[ad] = tk if ad == "tkinter" else mock.MagicMock()
    tk.filedialog, tk.messagebox, tk.simpledialog = sys.modules["tkinter.filedialog"], sys.modules["tkinter.messagebox"], sys.modules["tkinter.simpledialog"]
    sys.modules.pop("can.studio", None)
    import can.studio as st
    return st


class StudioDumanTests(unittest.TestCase):
    def setUp(self):
        self.eski = {k: sys.modules.get(k) for k in ("tkinter", "tkinter.filedialog", "tkinter.messagebox", "tkinter.simpledialog", "can.studio")}
        self.st = studio_yukle()
        self.s = self.st.Studio.__new__(self.st.Studio)
        self.s.root = mock.MagicMock()
        self.s.editor, self.s.output = SahteMetin(), SahteMetin()
        self.s.lib_list, self.s.lib_filter, self.s.lib_info = SahteListe(), SahteGiris(), mock.MagicMock()
        from can.belge import Belge, Kurtarma
        import tempfile
        self._kd = tempfile.TemporaryDirectory()
        self.s.belge, self.s.kurtarma = Belge(""), Kurtarma(self._kd.name)
        self.s.granted_capabilities, self.s._prompt, self.s._renk_zamani = frozenset(), "", None

    def tearDown(self):
        self._kd.cleanup()
        for k, v in self.eski.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_constructs_with_fake_tk(self):
        self.st.Studio(mock.MagicMock())

    def test_library_fill_filter_and_add(self):
        self.s._fill_library()
        self.assertGreater(len(self.s.lib_list.satirlar), 100)
        self.s.lib_filter.m = "csv_alan"
        self.s._fill_library()
        self.assertEqual(len(self.s.lib_list.satirlar), 1)
        self.s.lib_list.secim = (0,)
        self.s.editor.metin = "yazdır(1)\n"
        self.s.add_from_library()
        self.assertIn('içe_aktar "std/csv.can"', self.s.editor.metin)
        self.assertIn("csv_alan", self.s.editor.metin)

    def test_highlight_tags(self):
        self.s.editor.metin = '# a\nlet x = "s" + 1\n'
        self.s._highlight()
        self.assertEqual({e[0] for e in self.s.editor.etiketler}, {"yorum", "anahtar", "metin", "sayi"})

    def test_error_line_is_marked(self):
        self.s.editor.metin = "yazdır(1)\nyazdır(yok)\n"
        self.s.run()
        self.assertTrue(any(e[0] == "hata_satiri" for e in self.s.editor.etiketler), self.s.output.metin)

    def test_input_goes_through_the_dialog(self):
        self.s.editor.metin = 'let a = istem("Adın? ")\nyazdır("Selam " + a)\n'
        with mock.patch.object(self.st, "girdi_sor", return_value="Can") as g:
            self.s.run()
        self.assertEqual(g.call_args[0][2], "Adın? ")
        self.assertIn("Selam Can", self.s.output.metin)

    def test_cancelled_input_message(self):
        self.s.editor.metin = 'let a = istem("x")\nyazdır(a)\n'
        with mock.patch.object(self.st, "girdi_sor", return_value=None):
            self.s.run()
        self.assertIn("Girdi iptal edildi", self.s.output.metin)

    def test_theme_and_dialog_have_turkish_buttons(self):
        import inspect
        kaynak = inspect.getsource(self.st.girdi_sor)
        self.assertIn('"Tamam"', kaynak)
        self.assertIn('"Vazgeç"', kaynak)
        self.assertNotIn("Cancel", kaynak)
        self.st.tema_uygula(mock.MagicMock())

    def test_failed_open_keeps_editor_and_path(self):
        self.s.editor.metin = "önemli"
        self.s.belge.yeni("önemli")
        self.st.filedialog.askopenfilename.return_value = "/yok/yok.can"
        self.s.open()
        self.assertEqual(self.s.editor.metin, "önemli")
        self.assertIsNone(self.s.path)
        self.assertTrue(self.st.messagebox.showerror.called)

    def test_unsaved_changes_ask_before_new_open_example_and_close(self):
        self.s.editor.metin = "değişti"
        self.s.belge.yeni("eski")
        with mock.patch.object(self.st, "uc_secenek", return_value="vazgec") as q:
            self.s.new(); self.s.load_example("01_merhaba.can"); self.s.close()
            self.st.filedialog.askopenfilename.return_value = "/x.can"
            self.s.open()
        self.assertEqual(q.call_count, 4)
        self.assertEqual(self.s.editor.metin, "değişti")
        self.s.root.destroy.assert_not_called()
        with mock.patch.object(self.st, "uc_secenek", return_value="atla"):
            self.s.close()
        self.s.root.destroy.assert_called_once()

    def test_clean_document_does_not_ask(self):
        self.s.editor.metin = "aynı"
        self.s.belge.yeni("aynı")
        with mock.patch.object(self.st, "uc_secenek") as q:
            self.s.new()
        q.assert_not_called()

    def test_save_conflict_asks_and_cancel_writes_nothing(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.can"
            f.write_text("bir", encoding="utf-8")
            self.s.belge.ac(f)
            f.write_text("dışarıdan", encoding="utf-8")
            self.s.editor.metin = "benim"
            with mock.patch.object(self.st, "evet_hayir", return_value=False):
                self.assertFalse(self.s.save())
            self.assertEqual(f.read_text(encoding="utf-8"), "dışarıdan")
            with mock.patch.object(self.st, "evet_hayir", return_value=True):
                self.assertTrue(self.s.save())
            self.assertEqual(f.read_text(encoding="utf-8"), "benim")

    def test_goto_and_recovery_loop(self):
        self.s.editor.metin = "a\nb\nc"
        self.s.editor.index = lambda ad: "3.1"
        calls = []
        self.s.editor.mark_set = lambda *a: calls.append(a)
        with mock.patch.object(self.st, "girdi_sor", return_value="2"):
            self.assertEqual(self.s.goto(), "break")
        self.assertIn(("insert", "2.0"), calls)
        self.s.belge.yeni("a")
        self.s._kurtarma_dongusu()
        self.assertTrue(self.s.kurtarma.dosya.exists())   # değişmiş metin kurtarmaya yazıldı
        self.s.belge.yeni(self.s.editor.metin)
        self.s._kurtarma_dongusu()
        self.assertFalse(self.s.kurtarma.dosya.exists())  # temizse dosya silinir

    def test_recovery_offer_restores_or_deletes(self):
        from can.belge import Kurtarma
        eski = Kurtarma(self._kd.name, pid=999_999_999)
        eski.yaz("/a/prog.can", "kurtarılan metin")
        with mock.patch.object(self.st, "evet_hayir", return_value=True) as q:
            self.s._kurtarma_sor()
        self.assertIn("prog.can", q.call_args[0][2])
        self.assertEqual(self.s.editor.metin, "kurtarılan metin")
        self.assertTrue(self.s.belge.degisti_mi(self.s.editor.metin))   # kaydedilene kadar uyarı çıkar
        self.assertFalse(eski.dosya.exists())                           # kayıt tüketildi
        eski.yaz(None, "başka")
        with mock.patch.object(self.st, "evet_hayir", return_value=False):
            self.s._kurtarma_sor()
        self.assertEqual(self.s.editor.metin, "kurtarılan metin")
        self.assertFalse(eski.dosya.exists())


    def test_recovery_close_keeps_file_and_defaults_to_restore(self):
        from can.belge import Kurtarma
        eski = Kurtarma(self._kd.name, pid=999_999_998)
        eski.yaz("/a/prog.can", "kalsın")
        with mock.patch.object(self.st, "evet_hayir", return_value=None) as q:
            self.s._kurtarma_sor()
        self.assertEqual(q.call_args.kwargs.get("varsayilan"), "evet")
        self.assertIsNone(q.call_args.kwargs.get("kapat"))
        self.assertTrue(eski.dosya.exists())          # çarpı/Esc: kurtarma dosyası silinmez
        self.assertNotEqual(self.s.editor.metin, "kalsın")
        eski.dosya.unlink()
