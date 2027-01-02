"""The kernel's RAM file system (0.97.0, decision 0039): random operations against a Python dict, on the VM and
natively; limits and error codes; no leaked blocks; the shell commands in the v86 emulator."""
import random
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.native import emulate
from can.native.x86 import run_x86
try:
    from test_x86 import HAVE, HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE, HAVE_NASM

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port"})
HEAP = 0x1000000 - 0xA00000 - 8
DIR_BLOCK = 128 * 48


def source(body):
    return ('içe_aktar "dosya.can"\n' + "yigin_hazirla()\nyazdır(fs_hazirla())\n" + body)


def run_vm(body):
    out = []
    run_program(source(body), grants=GRANTS, output=out.append, engine="vm", root=KERNEL, max_steps=20_000_000)
    return out[1:]


def run_native(body):
    out = []
    run_x86(lower_statements(load_program(source(body), KERNEL)), GRANTS, out.append)
    return out[1:]


class Model:
    def __init__(self):
        self.files = {}

    @staticmethod
    def valid(name):
        return 1 <= len(name) <= 31 and all(33 <= ord(c) <= 126 for c in name)

    def write(self, name, text, append):
        if not self.valid(name):
            return 1
        if name not in self.files and len(self.files) >= 32:
            return 2
        self.files[name] = (self.files.get(name, "") if append else "") + text
        return 0

    def delete(self, name):
        return 0 if self.files.pop(name, None) is not None else 1


NAMES = [f"f{i}.txt" for i in range(40)] + ["", " ", "has space", "x" * 31, "x" * 32, "tab\tname"]


def random_script(seed, steps):
    rng = random.Random(seed)
    model, lines, expect = Model(), [], []
    for _ in range(steps):
        roll, name = rng.random(), rng.choice(NAMES)
        text = "".join(rng.choice("abcdefghij0123456789 .,") for _ in range(rng.choice([0, 1, 5, 30, 120])))
        if roll < 0.35:
            append = rng.random() < 0.3
            lines.append(f'yazdır(fs_yaz_metin("{name}", "{text}", {int(append)}))')
            expect.append(str(model.write(name, text, append)))
        elif roll < 0.6:
            lines.append(f'yazdır(fs_oku_metin("{name}"))')
            expect.append(model.files.get(name, ""))
        elif roll < 0.8:
            lines.append(f'yazdır(fs_sil_metin("{name}"))')
            expect.append(str(model.delete(name)))
        else:
            lines.append("yazdır(fs_say())")
            expect.append(str(len(model.files)))
        lines.append("yazdır(yigin_dogrula())")
        expect.append("0")
    return "\n".join(lines) + "\n", expect, model


class RamFs(unittest.TestCase):
    def test_basic_cycle(self):
        out = run_vm('yazdır(fs_yaz_metin("a.txt", "merhaba", 0))\nyazdır(fs_yaz_metin("a.txt", " dunya", 1))\n'
                     'yazdır(fs_oku_metin("a.txt"))\nyazdır(fs_yaz_metin("a.txt", "yeni", 0))\nyazdır(fs_oku_metin("a.txt"))\n'
                     'yazdır(fs_sil_metin("a.txt"))\nyazdır(fs_sil_metin("a.txt"))\nyazdır(fs_say())\n')
        self.assertEqual(out, ["0", "0", "merhaba dunya", "0", "yeni", "0", "1", "0"])

    def test_random_operations_match_the_model_on_the_vm(self):
        for seed in range(4):
            body, expect, _ = random_script(seed, 60)
            self.assertEqual(run_vm(body), expect, seed)

    @unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
    def test_random_operations_match_the_model_natively(self):
        for seed in (10, 11):
            body, expect, _ = random_script(seed, 60)
            self.assertEqual(run_native(body), expect, seed)

    def test_directory_limit_and_name_rules(self):
        body = "".join(f'yazdır(fs_yaz_metin("n{i}", "x", 0))\n' for i in range(129))
        out = run_vm(body + 'yazdır(fs_yaz_metin("n0", "y", 0))\nyazdır(fs_sil_metin("n1"))\nyazdır(fs_yaz_metin("zz", "z", 0))\n'
                     'yazdır(fs_say())\nyazdır(fs_yaz_metin("", "z", 0))\nyazdır(fs_yaz_metin("a b", "z", 0))\n')
        self.assertEqual(out[:128], ["0"] * 128)
        self.assertEqual(out[128:], ["2", "0", "0", "0", "128", "1", "1"])

    # the VM stops a program after a million operations, and copying a megabyte byte by byte is more than that
    @unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
    def test_big_files_and_running_out_of_memory(self):
        body = ('bellek_yaz8(0x1100, 97)\nbellek_yaz8(0x1101, 98)\n'
                'yazdır(fs_yaz(0x1100, 1, 0x800000, 4194304, 0))\n'    # a: 4 MiB
                'yazdır(fs_yaz(0x1101, 1, 0x800000, 4194304, 0))\n'    # b: does not fit next to it
                'yazdır(fs_yaz(0x1101, 1, 0x800000, 4194305, 0))\n'    # b: over the file limit
                'yazdır(fs_boyut(0x1100, 1))\nyazdır(fs_boyut(0x1101, 1))\n'
                'yazdır(fs_sil(0x1100, 1))\nyazdır(fs_yaz(0x1101, 1, 0x800000, 4194304, 0))\n'
                'yazdır(yigin_dogrula())\n')
        self.assertEqual(run_native(body), ["0", "3", "4", "4194304", "-1", "0", "0", "0"])

    @unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
    def test_a_refused_append_changes_nothing(self):
        body = ('yazdır(fs_yaz_metin("k", "eski", 0))\nbellek_yaz8(0x1100, 107)\n'
                'yazdır(fs_yaz(0x1100, 1, 0x800000, 4194304, 0))\nyazdır(fs_yaz(0x1100, 1, 0x800000, 4194304, 1))\n'
                'yazdır(fs_boyut(0x1100, 1))\n')
        # first call replaces "eski" by 4 MiB, the append would need 8 MiB: refused as too big
        self.assertEqual(run_native(body), ["0", "0", "4", "4194304"])

    def test_nothing_leaks(self):
        rng = random.Random(5)
        lines = [f'yazdır(fs_yaz_metin("f{i}", "{"x" * rng.randrange(0, 150)}", {rng.randrange(2)}))' for i in range(50)]
        lines += [f'yazdır(fs_sil_metin("f{i}"))' for i in range(50)]
        lines += ["yigin_durumu()", "yazdır(bellek_oku32(1696))", "yazdır(bellek_oku32(1700))", "yazdır(bellek_oku32(1708))"]
        out = run_vm("\n".join(lines) + "\n")
        used, free, blocks = out[-3:]
        self.assertEqual(used, str(DIR_BLOCK))                      # only the directory itself is still allocated
        self.assertEqual(int(free) + int(used) + 8 * int(blocks), HEAP + 8)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class Shell(unittest.TestCase):
    def test_commands_in_the_emulator(self):
        from can.cli import _load_module
        from can.native.bare import build_image
        cmds = ["dizin", "dosya notlar.txt merhaba dunya", "ekle notlar.txt  !!", "goster notlar.txt", "dosya bos", "dizin",
                "goster yok", "sil notlar.txt", "sil notlar.txt", "dizin", "dosya", "yigin", "dur"]
        keys = [(300 if i == 0 else 100, c + "\n", "can> ") for i, c in enumerate(cmds)]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS), seconds=40, keys=keys)
        self.assertTrue(r["ended"], r)
        text = r["serial"]
        for part in ("can> dizin\n0 dosya\n", "can> dosya notlar.txt merhaba dunya\ntamam\n", "can> goster notlar.txt\nmerhaba dunya!!\n",
                     "notlar.txt  15 bayt\nbos  0 bayt\n2 dosya\n", "can> goster yok\nhata: dosya yok\n",
                     "can> sil notlar.txt\nsilindi\n", "can> sil notlar.txt\nhata: dosya yok\n", "bos  0 bayt\n1 dosya\n",
                     "hata: gecersiz dosya adi (1..31 gorunur karakter, bosluksuz)\n",
                     "kullanilan: 6144, bos: 6285296, en buyuk bos: 6285296, blok: 2\nzincir tutarli\n"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
