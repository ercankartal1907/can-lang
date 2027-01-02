"""CAN Studio'nun pencere dışı mantığı (2.8.3): std/ kütüphaneleri, hata ipuçları, yardımcı kutusu."""
import tempfile
import unittest
from pathlib import Path

from can import studio_core


def calis(kaynak, grants=frozenset({"console.write"}), root=None):
    satirlar = []
    with tempfile.TemporaryDirectory() as d:
        studio_core.run_source(kaynak, grants, sandbox=d, root=root or d, output=satirlar.append)
    return satirlar


class RunSourceTests(unittest.TestCase):
    def test_runs_programs_that_import_the_standard_library(self):
        self.assertEqual(calis('içe_aktar "std/matematik.can"\nyazdır(faktoriyel(5))\n'), ["120"])

    def test_plain_program_and_error_with_hint(self):
        self.assertEqual(calis('yazdır("selam")\n'), ["selam"])
        satirlar = calis("yazdır(uzunlk([1]))\n")
        self.assertTrue(satirlar[0].startswith("HATA:"))
        self.assertIn("uzunluk", satirlar[1])

    def test_missing_permission_is_reported(self):
        satirlar = calis('yazdır(dosya_oku("a.txt"))\n')
        self.assertTrue(satirlar[0].startswith("HATA:"))

    def test_invalid_grant_is_reported(self):
        satirlar = calis('yazdır(1)\n', grants=frozenset({"yok.izin"}))
        self.assertTrue(satirlar[0].startswith("HATA:"))


class HelperReplyTests(unittest.TestCase):
    def test_empty_request_checks_the_program(self):
        self.assertIn("uzunluk", studio_core.helper_reply("", "yazdır(uzunlk([1]))\n"))
        self.assertIn("yolunda", studio_core.helper_reply("", 'yazdır("a")\n'))

    def test_single_word_completes_and_sentence_suggests(self):
        self.assertIn("uzunluk", studio_core.helper_reply("uz"))
        self.assertIn("asal", studio_core.helper_reply("asal sayıları bul"))

    def test_ai_prefix_without_key_goes_offline(self):
        import os
        eski = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            self.assertIn("ANTHROPIC_API_KEY", studio_core.helper_reply("ai asal sayı bul"))
        finally:
            if eski is not None:
                os.environ["ANTHROPIC_API_KEY"] = eski

    def test_insert_text(self):
        self.assertIn("liste_sirala", studio_core.insert_text_for("listeyi sırala"))
        self.assertEqual(studio_core.insert_text_for("xqzv wkj"), "")


class StudioFileTests(unittest.TestCase):
    def test_studio_module_parses_and_uses_core(self):
        import ast
        kaynak = (Path(__file__).resolve().parent.parent / "can" / "studio.py").read_text(encoding="utf-8")
        ast.parse(kaynak)
        self.assertIn("run_source", kaynak)
        self.assertIn("helper_reply", kaynak)


if __name__ == "__main__":
    unittest.main()
