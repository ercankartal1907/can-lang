"""std/istatistik.can (2.11.2, decision 0115)."""
import subprocess, sys, tempfile, unittest
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent

def can(kaynak, motor):
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "p.can"
        y.write_text(kaynak, encoding="utf-8")
        return subprocess.run([sys.executable, "-m", "can", str(y), "--engine", motor], cwd=KOK, capture_output=True, text=True, encoding="utf-8")

class IstatistikTests(unittest.TestCase):
    def test_both_engines(self):
        k = 'içe_aktar "std/istatistik.can"\nyazdır(ist_medyan([5, 1, 3]))\nyazdır(ist_medyan([4, 1, 3, 2]))\nyazdır(ist_mod([1, 2, 2, 3, 3, 3, 4]))\nyazdır(ist_aralik([4, 9, 1]))\nyazdır(ist_varyans([2, 4, 4, 4, 5, 5, 7, 9]))\nyazdır(ist_standart_sapma([2, 4, 4, 4, 5, 5, 7, 9]))\nyazdır(ist_yuzde(25, 200))\nyazdır(ist_mod([7]))\n'
        for m in ("interp", "vm"):
            r = can(k, m)
            self.assertEqual(r.stdout.split(), ["3", "2", "3", "8", "4", "2", "12", "7"], (m, r.stderr))

    def test_helper_knows_it(self):
        from can import yardimci
        o = yardimci.oner_metni("medyan hesapla")
        self.assertIn("ist_medyan", o)


class JsonKacisTests(unittest.TestCase):
    def test_escapes_on_both_engines(self):
        k = 'içe_aktar "std/json.can"\nyazdır(json_deger("{\\"a\\": \\"A\\\\u0042\\\\u00e9 x\\\\/y\\"}", "a"))\nyazdır(json_deger("{\\"a\\": \\"\\\\u12\\"}", "a"))\n'
        for m in ("interp", "vm"):
            r = can(k, m)
            self.assertEqual(r.stdout.splitlines(), ["AB? x/y", "u12"], (m, r.stderr))
