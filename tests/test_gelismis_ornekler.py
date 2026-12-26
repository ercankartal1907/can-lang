"""examples/gelismis: standart kütüphaneyi kullanan gerçek programlar (2.8.2). Her biri yorumlayıcıda ve VM'de
.girdi ile çalışır ve .beklenen çıktısını verir."""
import subprocess
import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DIR = KOK / "examples" / "gelismis"


class GelismisOrnekTests(unittest.TestCase):
    def test_every_program_has_input_and_expected_output(self):
        programlar = sorted(p.stem for p in DIR.glob("*.can"))
        self.assertGreaterEqual(len(programlar), 5)
        for ad in programlar:
            self.assertTrue((DIR / f"{ad}.girdi").is_file(), ad)
            self.assertTrue((DIR / f"{ad}.beklenen").is_file(), ad)

    def test_programs_print_what_they_should_on_both_engines(self):
        for yol in sorted(DIR.glob("*.can")):
            for motor in ("interp", "vm"):
                with self.subTest(program=yol.name, motor=motor):
                    r = subprocess.run([sys.executable, "-m", "can", str(yol), "--allow", "console.read", "--engine", motor],
                                       cwd=KOK, input=yol.with_suffix(".girdi").read_text(encoding="utf-8"),
                                       capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertEqual(r.stdout, yol.with_suffix(".beklenen").read_text(encoding="utf-8"))

    def test_checker_finds_nothing_to_complain_about(self):
        from can import yardimci
        for yol in sorted(DIR.glob("*.can")):
            with self.subTest(program=yol.name):
                for no, mesaj in yardimci.kontrol(yol.read_text(encoding="utf-8")):
                    self.assertNotIn("tanımsız", mesaj, f"{yol.name}:{no} {mesaj}")


if __name__ == "__main__":
    unittest.main()
