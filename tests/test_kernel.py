"""Freestanding kernel, boot image and emulator (0.93.0, decision 0035).

Kernel logic is tested on the VM against the simulated machine; the boot tests run the real image in the v86
emulator and skip themselves when nasm or v86 are missing. Nothing here claims QEMU or real hardware."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.ir.machine import Machine
from can.native import emulate
from can.native.bare import FLOPPY_SIZE, build_image, build_kernel
from can.native.x86 import X86Error, run_x86
try:
    from test_x86 import HAVE, HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE, HAVE_NASM

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "kernel"
BARE = frozenset({"console.write", "hardware.memory", "hardware.port"})
CAN_BOOT = HAVE_NASM and emulate.available()


def module(src, root=None):
    return lower_statements(load_program(src, root))


def image(src, grants=BARE, root=None):
    return build_image(module(src, root), grants)


def boot(src, grants=BARE, **kw):
    return emulate.boot(image(src, grants), **kw)


class Constants(unittest.TestCase):
    SRC = "let ADRES = 0xB8000\nlet AD = \"can\"\nfn f(x: tam): tam\n return x + ADRES\nend\nyazdır(f(1))\nyazdır(AD)\n"

    def test_functions_read_literal_constants(self):
        for engine in ("vm", "native", "wasm"):
            if engine == "native" and not HAVE:
                continue                                 # needs nasm, ld and 32-bit programs
            out = []
            run_program(self.SRC, grants=frozenset({"console.write"}), output=out.append, engine=engine)
            self.assertEqual(out, ["753665", "can"], engine)

    def test_a_reassigned_name_is_not_a_constant(self):
        with self.assertRaises(CANError):
            run_program("let a = 1\na = 2\nfn f(): tam\n return a\nend\nyazdır(f())\n",
                        grants=frozenset({"console.write"}), output=lambda t: None, engine="vm")

    def test_a_computed_value_is_not_a_constant(self):
        with self.assertRaises(CANError):
            run_program("let a = 1 + 1\nfn f(): tam\n return a\nend\nyazdır(f())\n",
                        grants=frozenset({"console.write"}), output=lambda t: None, engine="vm")

    def test_a_local_shadows_the_constant(self):
        out = []
        run_program("let a = 1\nfn f(): tam\n let a = 5\n return a\nend\nyazdır(f())\n",
                    grants=frozenset({"console.write"}), output=out.append, engine="vm")
        self.assertEqual(out, ["5"])


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Shifts(unittest.TestCase):
    def test_64_bit_shifts_match_the_vm(self):
        src = "".join(f"yazdır({f}({a}, {n}))\n" for f in ("sola_kaydır", "sağa_kaydır")
                       for a in ("1", "3", "(0 - 1000000000000)", "9223372036854775807", "(0 - 9223372036854775807)")
                       for n in (0, 1, 31, 32, 33, 40, 62, 63))
        vm, nat = [], []
        run_program(src, grants=frozenset({"console.write"}), output=vm.append, engine="vm")
        run_program(src, grants=frozenset({"console.write"}), output=nat.append, engine="native")
        self.assertEqual(vm, nat)

    def test_out_of_range_count_traps_the_same(self):
        for n in ("64", "0 - 1"):
            src = f"let k = {n}\nyazdır(sola_kaydır(1, k))\n"
            msgs = []
            for engine in ("vm", "native"):
                with self.assertRaises(CANError) as cm:
                    run_program(src, grants=frozenset({"console.write"}), output=lambda t: None, engine=engine)
                msgs.append(str(cm.exception))
            self.assertEqual(msgs[0], msgs[1])


@unittest.skipUnless(HAVE_NASM, "nasm is not available")
class Image(unittest.TestCase):
    def test_image_layout(self):
        img = image('yazdır("x")\n')
        self.assertEqual(len(img), FLOPPY_SIZE)
        self.assertEqual(img[510:512], b"\x55\xaa")

    def test_kernel_fits_and_is_deterministic(self):
        a = build_kernel(module('yazdır("x")\n'), BARE)
        self.assertEqual(a, build_kernel(module('yazdır("x")\n'), BARE))
        self.assertLess(len(a), 0x70000)

    def test_hosted_only_features_are_refused(self):
        with self.assertRaises(X86Error):
            image("yazdır(satır_oku())\n")


@unittest.skipUnless(CAN_BOOT, "nasm or the v86 emulator (tools/setup_v86.sh) is not available")
class Boot(unittest.TestCase):
    def test_print_reaches_serial_and_screen(self):
        r = boot('yazdır("Merhaba, CAN OS!")\nyazdır(6 * 7)\n')
        self.assertTrue(r["ended"], r)
        self.assertEqual(r["serial"], "Merhaba, CAN OS!\n42\n\x04".replace("\x04", ""))
        self.assertTrue(r["screen"].startswith("Merhaba, CAN OS!\n42"))

    def test_trap_shows_panic(self):
        r = boot("let a = 0\nyazdır(5 % a)\n")
        self.assertTrue(r["ended"], r)
        self.assertIn("PANIK: ", r["serial"])
        self.assertIn("PANIK: ", r["screen"])

    def test_program_drives_real_hardware(self):
        src = ('bellek_yaz16(0xB8000 + 160, 0x1F41)\n'
               'port_yaz8(0x3F8, 90)\nport_yaz8(0x3F8, 10)\n'
               'yazdır(bellek_oku16(0xB8000 + 160))\n')
        r = boot(src)
        self.assertTrue(r["ended"], r)
        self.assertEqual(r["serial"].split("\n")[:2], ["Z", "8001"])
        self.assertEqual(r["screen"].split("\n")[1][:1], "A")

    def test_memory_above_the_hosted_limit(self):
        r = boot("bellek_yaz32(0x900000, 305419896)\nyazdır(bellek_oku32(0x900000))\nyazdır(bellek_oku8(0x900003))\n")
        self.assertEqual(r["serial"].split("\n")[:2], ["305419896", "18"])

    SESSION = ["yardim", "topla 40 2", "carp 0x10 3", "yanki merhaba  dunya", "yaz 0x940010 171", "oku 0x940010",
               "oku 0x1000000", "yaz 0x1000 1", "yaz 0x940000 256", "bellek", "foo", "topla 1", "topla 1x 2", "topla 1a 2", "dur"]
    EXPECT = ["42", "48", "merhaba  dunya", "tamam", "0x940010: 0xAB", "hata: gecerli bir adres gerekli (0 .. 0xFFFFFF)",
              "hata: yalnizca 0x940000..0x97FFFF ya da ayrilmis blok yazilabilir", "hata: deger 0 .. 255 olmali",
              "bellek sinamasi: 0 hata", "hata: bilinmeyen komut (yardim yazin)", "hata: iki sayi gerekli",
              "hata: gecersiz sayi", "hata: gecersiz sayi", "Cekirdek durdu."]

    def test_the_shell_runs_a_session_in_the_emulator(self):
        from can.cli import _load_module
        keys = [(300 if i == 0 else 100, c + "\n", "can> ") for i, c in enumerate(self.SESSION)]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", BARE), BARE), seconds=40, keys=keys)
        self.assertTrue(r["ended"], r)
        lines = r["serial"].split("\n")
        self.assertEqual(lines[0], "CAN OS 2.18.21")
        got = [l for l in lines if not l.startswith(("can> ", " ", "komutlar")) and l]
        self.assertEqual(got[1:], self.EXPECT)          # got[0] is the banner
        self.assertEqual(r["serial"].count("can> "), len(self.SESSION))

    def test_keyboard_shift_and_backspace_in_the_emulator(self):
        from can.cli import _load_module
        keys = [(300, "yanki Ab!?x", "can> "), (100, "\x01[14,142,14,142]", "Ab!?x"), (100, "Z\ndur\n", "")]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", BARE), BARE), keys=keys)
        self.assertTrue(r["ended"], r)
        self.assertIn("can> yanki Ab!?x\x08\x08Z\nAb!Z\n", r["serial"])


SHIFT, SHIFT_UP, BACKSPACE, ENTER = 0x2A, 0xAA, 0x0E, 0x1C
A, ONE = 0x1E, 0x02
SET1 = {c: i + 2 for i, c in enumerate("1234567890")}              # written out by hand, independent of the driver tables
SET1.update(zip("qwertyuiop", range(0x10, 0x1A)))
SET1.update(zip("asdfghjkl", range(0x1E, 0x27)))
SET1.update(zip("zxcvbnm", range(0x2C, 0x33)))
SET1.update({" ": 0x39, "\n": 0x1C})


def scancodes(text):
    """Make and break codes of lower-case letters, digits, space and enter."""
    out = []
    for ch in text:
        out += [SET1[ch], SET1[ch] | 0x80]
    return out


class KernelOnTheVM(unittest.TestCase):
    """The same kernel source runs on the simulated machine, without any emulator."""

    def run_kernel(self, scancodes):
        machine = Machine()
        machine.keys = list(scancodes)
        src = (KERNEL / "ana.can").read_text(encoding="utf-8")
        run_program(src, grants=BARE, output=lambda t: None, engine="vm", machine=machine, root=KERNEL, max_steps=20_000_000)
        return machine

    def test_shell_session_on_the_simulated_machine(self):
        text = "topla 40 2\ncarp 0x10 3\nyaz 0x940010 171\noku 0x940010\nfoo\ndur\n"
        m = self.run_kernel(scancodes(text))
        serial = m.serial_text()
        for line in ("can> topla 40 2\n42\n", "can> carp 0x10 3\n48\n", "0x940010: 0xAB\n",
                     "hata: bilinmeyen komut (yardim yazin)\n", "Cekirdek durdu.\n"):
            self.assertIn(line, serial)
        self.assertEqual(m.read(0x940010, 1), 171)
        self.assertIn("Cekirdek durdu.", m.screen())

    def test_shift_and_backspace_on_the_simulated_machine(self):
        # y a n k i, space, shift+a, shift+1, backspace, enter, then dur
        keys = scancodes("yanki ") + [SHIFT, A, A | 0x80, ONE, ONE | 0x80, SHIFT_UP, BACKSPACE, BACKSPACE | 0x80] \
            + scancodes("\ndur\n")
        serial = self.run_kernel(keys).serial_text()
        self.assertIn("\nA\n", serial)

    def test_key_releases_and_unknown_codes_are_ignored(self):
        m = self.run_kernel([0xE0, 0x48, 0xE0, 0xC8] + scancodes("yanki h\n") + scancodes("dur\n"))
        self.assertIn("can> yanki h\nh\n", m.serial_text())

    def memory_test(self, machine=None):
        src = (KERNEL / "bellek_testi.can").read_text(encoding="utf-8") + "yazdır(bellek_sina(0x1000, 256))\n"
        out = []
        run_program(src, grants=BARE, output=out.append, engine="vm", machine=machine)
        return out

    def test_memory_test_passes_on_good_ram(self):
        self.assertEqual(self.memory_test(), ["0"])

    def test_memory_test_detects_a_stuck_bit(self):
        class Stuck(Machine):
            def write(self, address, width, value):
                super().write(address, width, value & ~1 if address == 0x1005 else value)
        out = self.memory_test(Stuck())
        self.assertGreater(int(out[0]), 0)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "can", *args], capture_output=True, text=True, cwd=ROOT,
                              env=dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8"))

    @unittest.skipUnless(HAVE_NASM, "nasm is not available")
    def test_build_bare_and_linux(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "a.can"); src.write_text('yazdır("selam")\n', encoding="utf-8")
            r = self.run_cli("build", str(src), "-o", str(Path(tmp, "a.img")))
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertEqual(Path(tmp, "a.img").stat().st_size, FLOPPY_SIZE)
            if not HAVE:
                return                                   # the Linux target needs ld and 32-bit programs
            r = self.run_cli("build", str(src), "--target", "linux", "-o", str(Path(tmp, "a.out")))
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertEqual(subprocess.run([str(Path(tmp, "a.out"))], capture_output=True, text=True).stdout, "selam\n")

    @unittest.skipUnless(HAVE_NASM, "nasm is not available")
    def test_build_a_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_cli("build", str(KERNEL / "can_os.canproj"), "-o", str(Path(tmp, "k.img")))
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_build_reports_errors(self):
        r = self.run_cli("build", "yok.can", "-o", "/tmp/yok.img")
        self.assertEqual(r.returncode, 1)
        self.assertIn("CAN Hatası", r.stdout)


if __name__ == "__main__":
    unittest.main()
