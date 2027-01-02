"""can yaz: yapay zekaya program yazdırma ve CAN ile denetleme döngüsü (2.11.1, decision 0113). Ağ kullanılmaz, model sahtedir."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can import yardimci

KOK = Path(__file__).resolve().parent.parent


def yanit(kod):
    return {"content": [{"type": "text", "text": "İşte program:\n```can\n" + kod + "```\nBitti."}]}


IYI = 'içe_aktar "std/matematik.can"\nyazdır(faktoriyel(5))\n'
KOTU_AD = 'yazdır(faktoriyl(5))\n'
KOTU_SOZDIZIMI = 'eğer doğru\n    yazdır(1)\n'      # son yok
KOTU_TUR = 'yazdır(1 + "a")\n'


class DogrulaTests(unittest.TestCase):
    def test_valid_program_passes(self):
        self.assertIsNone(yardimci.kaynak_dogrula(IYI))
        self.assertIsNone(yardimci.kaynak_dogrula('let ad = istem("Ad? ")\nyazdır("Selam " + ad)\n'))

    def test_broken_programs_are_caught(self):
        for kod in (KOTU_AD, KOTU_SOZDIZIMI, KOTU_TUR, 'içe_aktar "std/yok.can"\n'):
            with self.subTest(kod=kod):
                self.assertIsNotNone(yardimci.kaynak_dogrula(kod))

    def test_code_extraction(self):
        self.assertEqual(yardimci.kod_ayikla("x\n```can\nyazdır(1)\n```\ny"), "yazdır(1)\n")
        self.assertEqual(yardimci.kod_ayikla("```\nyazdır(2)\n```"), "yazdır(2)\n")
        self.assertEqual(yardimci.kod_ayikla("yazdır(3)"), "yazdır(3)\n")


class ProgramYazTests(unittest.TestCase):
    def test_first_try_good(self):
        gorulen = []
        sonuc = yardimci.program_yaz("faktöriyel yaz", anahtar="x", gonder=lambda g: gorulen.append(g) or yanit(IYI))
        self.assertTrue(sonuc["tamam"])
        self.assertEqual(sonuc["deneme"], 1)
        self.assertEqual(sonuc["kod"], IYI)
        self.assertEqual(len(gorulen), 1)
        self.assertIn("std/matematik.can", gorulen[0]["system"])

    def test_error_is_sent_back_and_fixed(self):
        cevaplar = [yanit(KOTU_AD), yanit(IYI)]
        gorulen = []

        def sahte(govde):
            gorulen.append([dict(m) for m in govde["messages"]])
            return cevaplar.pop(0)
        sonuc = yardimci.program_yaz("faktöriyel", anahtar="x", gonder=sahte)
        self.assertTrue(sonuc["tamam"])
        self.assertEqual(sonuc["deneme"], 2)
        son_mesaj = gorulen[1][-1]["content"]
        self.assertIn("faktoriyl", son_mesaj)
        self.assertEqual([m["role"] for m in gorulen[1]], ["user", "assistant", "user"])

    def test_gives_up_after_three_tries_and_reports(self):
        sayac = []
        sonuc = yardimci.program_yaz("x", anahtar="x", gonder=lambda g: sayac.append(1) or yanit(KOTU_TUR))
        self.assertFalse(sonuc["tamam"])
        self.assertEqual(len(sayac), 3)
        self.assertTrue(sonuc["hata"])

    def test_notes_mention_permissions(self):
        sonuc = yardimci.program_yaz("dosya", anahtar="x", gonder=lambda g: yanit('dosya_yaz("a.txt", "x")\n'))
        self.assertTrue(sonuc["tamam"])
        self.assertTrue(any("filesystem.write" in n for n in sonuc["notlar"]))

    def test_no_key_and_network_failure(self):
        self.assertEqual(yardimci.program_yaz("x", anahtar="")["hata"], "ANTHROPIC_API_KEY yok")

        def bozuk(_):
            raise OSError("ağ yok")
        sonuc = yardimci.program_yaz("x", anahtar="x", gonder=bozuk)
        self.assertFalse(sonuc["tamam"])
        self.assertIn("ulaşılamadı", sonuc["hata"])


class CliTests(unittest.TestCase):
    def calistir(self, argv):
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        env["PYTHONPATH"] = str(KOK)
        return subprocess.run([sys.executable, "-m", "can", "yaz"] + argv, cwd=KOK, capture_output=True, text=True, encoding="utf-8", env=env)

    def test_without_key_offers_the_offline_plan(self):
        r = self.calistir(["asal sayıları bul"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("ANTHROPIC_API_KEY", r.stdout)
        self.assertIn("asal_mi", r.stdout)

    def test_usage(self):
        self.assertEqual(self.calistir([]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
