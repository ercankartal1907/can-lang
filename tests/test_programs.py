"""Writing and running programs inside the OS (0.102.0, decision 0043), in the v86 emulator.

`duzenle` stores typed lines in a RAM file, `calistir` runs it with the small CAN-subset interpreter in
`kernel/yorumlayici.can`, which is itself CAN code running on the kernel."""
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_image
try:
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
_IMAGE = []


def _run(files, run):
    """`files`: {name: [lines]}; `run`: names to run. Returns the serial text after the last 'calistir' command."""
    if not _IMAGE:
        _IMAGE.append(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS))
    keys = []
    for name, lines in files.items():
        keys.append((300, f"duzenle {name}\n", "" if keys else "can>"))      # keys typed before the first prompt are lost
        keys += [(150, line + "\n", "") for line in lines] + [(150, ".\n", "")]
    marker = "\n--\n"
    for name in run:
        keys.append((300, f"calistir {name}\n", ""))
    keys.append((300, "yanki bitis\n", "calistir"))
    out = emulate.boot(_IMAGE[0], seconds=60, keys=keys, until="\nbitis\n")["serial"]
    return out.split(f"calistir {run[0]}\n", 1)[1]


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class ProgramTests(unittest.TestCase):
    def test_loops_conditions_and_arithmetic(self):
        out = _run({"p": ["i = 1", "while i <= 4", "if i % 2 == 0", 'yaz "cift ", i * i', "degilse", 'yaz "tek ", i', "end",
                          "i = i + 1", "end"]}, ["p"])
        self.assertIn("tek  1\ncift  4\ntek  3\ncift  16\n[bitti]", out)

    def test_signed_division_and_remainder_follow_c(self):
        out = _run({"q": ["yaz 100 / 7, 0 - 100 / 7, 100 % 7, 0 - 100 % 7, (2 + 3) * 4 - 1, 21 / 7, 49 % 7, 6 / 6"]}, ["q"])
        self.assertIn("14 -14 2 -2 19 3 0 1\n[bitti]", out)

    def test_errors_name_the_line(self):
        out = _run({"a": ["x = 1", "y = x / 0"], "b": ["yaz nope + 1"], "c": ["while 1", "end"], "d": ["if 1"]},
                   ["a", "b", "c", "d"])
        self.assertIn("hata (satir 2): sifira bolme", out)
        self.assertIn("hata (satir 1): tanimsiz degisken", out)
        self.assertIn("adim siniri asildi", out)
        self.assertIn("end eksik ya da fazla", out)

    def test_a_failing_expression_prints_nothing(self):
        out = _run({"b": ["yaz nope + 1"]}, ["b"])
        self.assertNotIn("1\n", out.split("hata")[0])


if __name__ == "__main__":
    unittest.main()
