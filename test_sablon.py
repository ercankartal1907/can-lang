"""can yeni şablonları (2.10.1, decision 0112) ve json_sayi gibi yeni JSON işlevleri."""
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from can import sablon, sunucu

KOK = Path(__file__).resolve().parent.parent


def can(argv, girdi=None, cwd=KOK):
    return subprocess.run([sys.executable, "-m", "can"] + argv, cwd=cwd, input=girdi, capture_output=True, text=True, encoding="utf-8",
                          env={**__import__("os").environ, "PYTHONPATH": str(KOK)})


class TemplateTests(unittest.TestCase):
    def test_every_template_is_created_and_the_cli_works(self):
        with tempfile.TemporaryDirectory() as d:
            for ad in ("web", "hesap", "oyun", "not", "veri"):
                r = can(["yeni", ad, f"p_{ad}"], cwd=d)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(any((Path(d) / f"p_{ad}").glob("*.can")), ad)
                self.assertIn("p_" + ad, r.stdout)

    def test_bad_names_and_existing_folders_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for kotu in ("../disari", "a/b", "/etc", "..", ".", "", "a b;rm"):
                with self.assertRaises(ValueError, msg=kotu):
                    sablon.olustur("web", kotu, Path(d))
            sablon.olustur("web", "bir", Path(d))
            with self.assertRaises(ValueError):
                sablon.olustur("web", "bir", Path(d))
            with self.assertRaises(ValueError):
                sablon.olustur("yok", "iki", Path(d))
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["bir"])

    def test_listing_without_arguments(self):
        r = can(["yeni"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("hesap", r.stdout)

    def test_every_template_program_runs(self):
        with tempfile.TemporaryDirectory() as d:
            for ad in ("web", "hesap", "oyun", "not", "veri"):
                sablon.olustur(ad, f"p_{ad}", Path(d))
            # hesap makinesi
            r = can([str(Path(d) / "p_hesap" / "hesap.can"), "--allow", "console.read"], "+\n2\n3\n/\n17\n5\n%\n9\n0\n*\n4\nx\nq\n")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("5\n", r.stdout); self.assertIn("3\n", r.stdout); self.assertIn("Sıfıra bölünmez.", r.stdout)
            # oyun: yanlış sayı, sayı olmayan, sonra çıkış (hak biter)
            r = can([str(Path(d) / "p_oyun" / "oyun.can"), "--allow", "console.read"], "abc\n" + "1\n" * 7)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Sayı yazmalısın.", r.stdout)
            self.assertTrue("Bildin!" in r.stdout or "Kaybettin" in r.stdout)
            # not defteri (iki kez çalışır, ikincisinde ilk not görünür)
            izin = "console.read,console.write,filesystem.read,filesystem.write,filesystem.list"
            klasor = Path(d) / "p_not"
            r1 = can([str(klasor / "notlar.can"), "--allow", izin, "--sandbox", str(klasor / "kutu")], "ilk not\n")
            r2 = can([str(klasor / "notlar.can"), "--allow", izin, "--sandbox", str(klasor / "kutu")], "\n")
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertIn("ilk not", r2.stdout)
            # web sitesi
            kaynak = (Path(d) / "p_web" / "site.can").read_text(encoding="utf-8")
            server = sunucu.create_server(program=sunucu.SiteProgram(kaynak, Path(d) / "p_web"), port=0)
            server.log = lambda m: None
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                import urllib.request
                url = f"http://127.0.0.1:{server.server_address[1]}"
                with urllib.request.urlopen(url + "/carpim?n=7", timeout=20) as resp:
                    self.assertIn("<td>70</td>", resp.read().decode("utf-8"))
                with urllib.request.urlopen(url + "/selam?ad=Can", timeout=20) as resp:
                    self.assertIn("Selam Can!", resp.read().decode("utf-8"))
            finally:
                server.shutdown(); server.server_close()


class FirstRunSandboxTests(unittest.TestCase):
    def test_listing_a_sandbox_that_does_not_exist_yet_gives_an_empty_list(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "p.can"
            yol.write_text("yazdır(uzunluk(dizin_listele()))\n", encoding="utf-8")
            r = can([str(yol), "--allow", "filesystem.list", "--sandbox", str(Path(d) / "yeni_kutu")])
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "0"), r.stderr)


class JsonReadHelpersTests(unittest.TestCase):
    def test_new_json_helpers_on_both_engines(self):
        kaynak = '''içe_aktar "std/json.can"
let j = "{\\"yas\\": 15, \\"fiyat\\": 2.5, \\"aktif\\": true, \\"ad\\": \\"Can\\"}"
yazdır(json_var_mi(j, "yas"))
yazdır(json_var_mi(j, "yok"))
yazdır(json_sayi(j, "yas", 0))
yazdır(json_sayi(j, "ad", 99))
yazdır(json_sayi(j, "yok", 7))
yazdır(json_ondalik(j, "fiyat", 0.0))
yazdır(json_mantiksal_oku(j, "aktif"))
'''
        for motor in ("interp", "vm"):
            with tempfile.TemporaryDirectory() as d:
                yol = Path(d) / "p.can"
                yol.write_text(kaynak, encoding="utf-8")
                r = can([str(yol), "--engine", motor])
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.split(), ["True", "False", "15", "99", "7", "2.5", "True"], motor)


if __name__ == "__main__":
    unittest.main()
