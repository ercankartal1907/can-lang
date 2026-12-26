"""std/rastgele.can (2.13.2, decision 0119)."""
import subprocess, sys, tempfile, unittest
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent

def can(k, m):
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "p.can"
        y.write_text(k, encoding="utf-8")
        return subprocess.run([sys.executable, "-m", "can", str(y), "--engine", m], cwd=KOK, capture_output=True, text=True, encoding="utf-8")

class RastgeleTests(unittest.TestCase):
    def test_deterministic_and_in_range(self):
        k = ('içe_aktar "std/rastgele.can"\nlet t = 42\nlet i = 0\niken i < 200\n    t = rastgele_sonraki(t)\n'
             '    let s = rastgele_aralik(t, 1, 6)\n    eğer s < 1 or s > 6\n        yazdır("DISARI")\n    son\n    i = i + 1\nson\n'
             'yazdır(rastgele_aralik(rastgele_sonraki(42), 1, 6))\nyazdır(rastgele_karistir([1, 2, 3, 4, 5], 7))\nyazdır(rastgele_sec([10, 20, 30], 5))\nyazdır(rastgele_aralik(1, 5, 5))\n')
        cikti = []
        for m in ("interp", "vm"):
            r = can(k, m)
            self.assertNotIn("DISARI", r.stdout)
            self.assertEqual(r.stdout.splitlines(), ["1", "[1, 3, 2, 4, 5]", "30", "5"], (m, r.stderr))

    def test_shuffle_is_permutation(self):
        k = 'içe_aktar "std/rastgele.can"\nlet s = rastgele_karistir([5, 3, 9, 1, 7, 2], 12345)\nyazdır(uzunluk(s))\nlet t = 0\nlet i = 0\niken i < 6\n    t = t + s[i]\n    i = i + 1\nson\nyazdır(t)\n'
        r = can(k, "vm")
        self.assertEqual(r.stdout.split(), ["6", "27"], r.stderr)
