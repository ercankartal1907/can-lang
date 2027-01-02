"""CAN 2.18.19 regression cases."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from can.engine import run_program
from can.ir.host import Host
from can.ir.machine import Machine
from can.errors import CANError

ROOT = Path(__file__).resolve().parents[1]


def run(src, engine="vm", root=ROOT, grants=()):
    output = []
    run_program(src, {"console.write", *grants}, root=root, sandbox=root, engine=engine,
                output=lambda x: output.append(str(x)))
    return output


class Regression(unittest.TestCase):
    def test_lazy_memory(self):
        with patch("can.ir.host.Machine", return_value=Machine(16)) as make:
            host = Host()
            make.assert_not_called()
            self.assertIs(host.machine, host.machine)
            make.assert_called_once_with()

    def test_game_fields(self):
        self.assertEqual(run('''içe_aktar "std/oyun.can"
let s = "xx=1;hata;x=ç=ş;x=5;=boş;a="
yazdır(oyun_al(s,"x"))
yazdır(oyun_al(s,"a"))
yazdır(oyun_al(s,";x"))
yazdır(oyun_koy(s,"x","İ"))
yazdır(oyun_koy("","a","7"))
'''), ["ç=ş", "", "", "xx=1;x=İ;x=İ;a=", "a=7"])

    def test_list_ownership(self):
        for snapshot in ["", "let old = a", "let old = a\nlet log = [a]"]:
            src = f"""let a = liste_yap(0,0)
{snapshot}
let i = 0
iken i < 4
    a = liste_ekle(a,i)
    i = i + 1
son
yazdır(a)
"""
            if snapshot:
                src += "yazdır(old)\n"
            self.assertEqual(run(src), ["[0, 1, 2, 3]"] + (["[]"] if snapshot else []))
        self.assertEqual(run("""let a = [8]
let b = [1]
let i = 0
iken i < 3
    b = a
    a = liste_ekle(a,i)
    i = i + 1
son
yazdır(b)
"""), ["[8, 0, 1]"])

    def test_short_circuit(self):
        src = """fn izle(): mantıksal
    yazdır("çağrı")
    döndür doğru
son
let a = [3]
yazdır(yanlış ve a[9] == 1)
yazdır(doğru veya izle())
yazdır(yanlış veya izle())
"""
        self.assertEqual(run(src), ["False", "True", "çağrı", "True"])

    def test_json_tr(self):
        import json
        tr = "ĞğŞşİıÖöÜüÇç"
        src = 'içe_aktar "std/json.can"\nyazdır(json_coz_metin(' + json.dumps(json.dumps(tr)) + '))'
        for engine in ("vm", "interp"):
            self.assertEqual(run(src, engine), [tr])

    def test_url_tr(self):
        from urllib.parse import quote_plus
        tr = "Çığ Şş+İı öÖüÜĞç"
        src = f'içe_aktar "std/web.can"\nyazdır(url_coz("{quote_plus(tr)}"))\nyazdır(url_coz("%Q0%2"))'
        for engine in ("vm","interp"):
            self.assertEqual(run(src, engine), [tr,"%Q0%2"])

    def test_imported_constant(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.can").write_text("let SAYI = 42\nlet D = [3,4]\nfn al(): tam\n    döndür SAYI + D[1]\nson\n")
            self.assertEqual(run('içe_aktar "a.can"\nyazdır(al())', "interp", root), ["46"])

    def test_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "test").write_text("ok")
            src = 'yazdır(dosya_var("test"))\nyazdır(dosya_var("yok"))'
            self.assertEqual(run(src, "interp", root, ["filesystem.read"]), ["True","False"])
            with self.assertRaises(CANError):
                run(src, "interp", root)
            with self.assertRaises(CANError):
                run('yazdır(dosya_var("../x"))', "interp", root, ["filesystem.read"])

    def test_codepoint(self):
        self.assertEqual(run('yazdır(kod_metin(351))\nyazdır(text_from_code(128512))', "interp"), ["ş","😀"])
        for v in ["-1","55296","1114112","doğru"]:
            with self.assertRaises(CANError):
                run(f'yazdır(kod_metin({v}))', "interp")

    def test_file_vm_and_links(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "f").touch()
            (root / "dir").mkdir()
            self.assertEqual(run('yazdır(file_exists("f"))\nyazdır(dosya_var("dir"))',
                                 "vm", root, ["filesystem.read"]), ["True","False"])
            try:
                (root / "link").symlink_to("f")
            except OSError:
                self.skipTest("symlink unavailable")
            for engine in ("vm","interp"):
                with self.assertRaisesRegex(Exception, "Sembolik"):
                    run('yazdır(dosya_var("link"))', engine, root, ["filesystem.read"])

    def test_utf8_limits(self):
        src = 'içe_aktar "std/web.can"\nyazdır(url_coz("%c5%9f+%E2%82%AC%F0%9F%98%80%ED%A0%80%C0%AF%"))'
        for engine in ("vm","interp"):
            self.assertEqual(run(src,engine), ["ş €😀%ED%A0%80%C0%AF%"])

    def test_constant_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.can").write_text("let X = 2\nfn degis(): tam\n    X = 3\n    döndür X\nson\n")
            with self.assertRaisesRegex(CANError, "sabit"):
                run('içe_aktar "a.can"\nyazdır(degis())', "interp", root)
            self.assertEqual(run('içe_aktar "a.can"\nfn oku(X: tam): tam\n    döndür X\nson\nyazdır(oku(7))', "interp",root), ["7"])

    def test_append_limit(self):
        with self.assertRaisesRegex(Exception, "eleman sayısı"):
            run("""let a = liste_yap(9999,0)
let i = 0
iken i < 2
    a = liste_ekle(a,i)
    i = i + 1
son""")

class WebAssemblyRegression(unittest.TestCase):
    def test_web_import(self):
        self.assertEqual(run('içe_aktar "std/web.can"\nyazdır(url_coz("a+b%C5%9F"))', "wasm"), ["a bş"])
        for engine in ("vm", "wasm"):
            for code in ("55296", "-1", "1114112"):
                with self.assertRaisesRegex(CANError, "Geçersiz karakter kodu: " + code):
                    run(f'yazdır(kod_metin({code}))', engine)
