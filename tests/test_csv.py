"""std/csv.can (2.14.2, decision 0122)."""
import subprocess, sys, tempfile, unittest
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent

def can(k, m):
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "p.can"
        y.write_text(k, encoding="utf-8")
        return subprocess.run([sys.executable, "-m", "can", str(y), "--engine", m], cwd=KOK, capture_output=True, text=True, encoding="utf-8")

class CsvTests(unittest.TestCase):
    def test_both_engines(self):
        k = ('içe_aktar "std/csv.can"\nlet a = csv_satir("ad,\\"Yılmaz, Can\\",\\"o \\"\\"iyi\\"\\"\\",5", ",")\nyazdır(uzunluk(a))\nyazdır(a[1])\nyazdır(a[2])\n'
             'yazdır(csv_satir_yaz(a, ","))\nyazdır(csv_alan("x;y;z", 2, ";"))\nyazdır(csv_alan("x;y", 5, ";") == "")\n'
             'let v = "ad,puan\\r\\nali,10\\r\\nveli,x\\r\\nayşe,32\\r\\n"\nyazdır(uzunluk(csv_satirlar(v)))\nyazdır(csv_sutun_topla(v, 1, ",", doğru))\nyazdır(uzunluk(csv_satir("", ",")))\n')
        beklenen = ["4", "Yılmaz, Can", 'o "iyi"', 'ad,"Yılmaz, Can","o ""iyi""",5', "z", "True", "4", "42", "1"]
        for m in ("interp", "vm"):
            r = can(k, m)
            self.assertEqual(r.stdout.splitlines(), beklenen, (m, r.stderr))
