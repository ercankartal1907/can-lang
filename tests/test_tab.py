"""Tab completion in the shell (2.1.0, decision 0080)."""
import unittest

from can.native import emulate
from tests.test_apps import HAVE_NASM, _boot

TAB = '\x01[15, 143]'


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class TabTests(unittest.TestCase):
    def test_completes_a_command_and_adds_a_space(self):
        out = _boot(["yan", TAB, "merhaba tab\n"])["serial"]
        self.assertIn("can> yanki merhaba tab\nmerhaba tab\n", out)

    def test_completes_a_file_name_in_a_directory(self):
        out = _boot(["ornekler\n", "say ornek/as", TAB, "\n"])["serial"]
        self.assertIn("say ornek/asal \n", out)
        self.assertRegex(out, r"\d+ satir, \d+ sozcuk, \d+ bayt")

    def test_extends_to_the_common_prefix_and_lists_the_rest(self):
        out = _boot(["ornekler\n", "say ornek/t", TAB, "\n"])["serial"]
        self.assertIn("ornek/t", out)
        self.assertIn("tahmin", out)
        self.assertIn("tugla", out)
        self.assertIn("top", out)

    def test_directory_gets_a_slash(self):
        out = _boot(["ornekler\n", "agac orn", TAB, "\n"])["serial"]
        self.assertIn("agac ornek/", out)


if __name__ == "__main__":
    unittest.main()
