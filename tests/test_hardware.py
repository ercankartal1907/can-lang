"""Raw memory, ports and byte-level text (0.92.0, decision 0034).

On the VM these calls go to a simulated machine (`can.ir.machine.Machine`); hosted native programs use a 16 MiB
array of the same size, so memory and text programs must print the same lines and stop with the same error text
on both. Ports exist only on the VM here and in the freestanding platform (tests/test_kernel.py)."""
import random
import unittest

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.ir.machine import Machine
from can.native.x86 import X86Error, run_x86
from can.security import KNOWN_CAPABILITIES
try:
    from test_x86 import HAVE            # the suite is discovered from the tests folder
except ImportError:
    from tests.test_x86 import HAVE

GRANT = frozenset({"console.write", "hardware.memory", "hardware.port"})


def vm_run(src, machine=None, grants=GRANT):
    out = []
    try:
        run_program(src, grants=grants, output=out.append, engine="vm", machine=machine)
        return out, None
    except CANError as exc:
        return out, str(exc)


def native_run(src, grants=GRANT):
    lower_statements(load_program(src))
    out = []
    try:
        run_x86(lower_statements(load_program(src)), grants, out.append)
        return out, None
    except CANError as exc:
        return out, str(exc)


def both(test, src, grants=GRANT):
    want = vm_run(src, grants=grants)
    if HAVE:
        test.assertEqual(want, native_run(src, grants), src)
    return want


class Memory(unittest.TestCase):
    def test_widths_and_little_endian(self):
        out, err = both(self, "bellek_yaz32(1000, 4294967295)\nbellek_yaz8(1000, 1)\nyazdır(bellek_oku32(1000))\nyazdır(bellek_oku16(1002))\n"
                              "yazdır(bellek_oku8(1001))\nbellek_yaz16(2000, 513)\nyazdır(bellek_oku8(2000))\nyazdır(bellek_oku8(2001))\n"
                              "yazdır(bellek_oku32(0))\nyazdır(bellek_oku8(16777215))\n")
        self.assertEqual((out[0], out[1], out[2], out[3], out[4]), ("4294967041", "65535", "255", "1", "2"))
        self.assertIsNone(err)

    def test_every_error_has_the_same_text(self):
        for src in ["yazdır(bellek_oku8(16777216))\n", "yazdır(bellek_oku32(16777213))\n", "yazdır(bellek_oku8(0 - 1))\n",
                    "yazdır(bellek_oku8(4294967296))\n", "bellek_yaz8(10, 256)\n", "bellek_yaz8(10, 0 - 1)\n",
                    "bellek_yaz16(10, 65536)\n", "bellek_yaz32(10, 4294967296)\n", "bellek_yaz8(16777216, 1)\n",
                    "bellek_yaz8(16777216, 999)\n", "yazdır(bellek_metin(10, 0 - 1))\n", "yazdır(bellek_metin(16777215, 2))\n",
                    "yazdır(bellek_metin(10, 1000001))\n", "bellek_yaz8(10, 200)\nyazdır(bellek_metin(10, 1))\n"]:
            out, err = both(self, src)
            self.assertIsNotNone(err, src)

    def test_text_from_memory(self):
        out, err = both(self, 'bellek_yaz8(100, 67)\nbellek_yaz8(101, 65)\nbellek_yaz8(102, 78)\nyazdır(bellek_metin(100, 3))\n'
                              'yazdır(uzunluk(bellek_metin(100, 3)))\nyazdır(bellek_metin(100, 0) == "")\n')
        self.assertEqual((out, err), (["CAN", "3", "True"], None))

    def test_text_from_memory_is_utf8(self):
        def yaz(baytlar):
            return "".join(f"bellek_yaz8({100 + i}, {b})\n" for i, b in enumerate(baytlar))
        # "ışğ" = ı(C4 B1) ş(C5 9F) ğ(C4 9F); 3 characters, 6 bytes; 4-byte emoji counts as one
        ok = "ışğ".encode("utf-8")
        out, err = both(self, yaz(ok) + "yazdır(bellek_metin(100, 6))\nyazdır(uzunluk(bellek_metin(100, 6)))\n"
                        + yaz("a😀b".encode("utf-8")) + "yazdır(uzunluk(bellek_metin(100, 6)))\n")
        self.assertEqual((out, err), (["ışğ", "3", "3"], None))
        for kotu in ([0xC4], [0xC0, 0x80], [0xE0, 0x80, 0x80], [0xED, 0xA0, 0x80], [0xF4, 0x90, 0x80, 0x80], [0xC4, 0x41], [0xFF]):
            out, err = both(self, yaz(kotu) + f"yazdır(bellek_metin(100, {len(kotu)}))\n")
            self.assertEqual(err, "Bellek metni UTF-8 olmalı.", kotu)

    def test_denied_without_the_capability(self):
        out, err = both(self, "yazdır(bellek_oku8(0))\n", frozenset({"console.write"}))
        self.assertEqual(err, "İzin reddedildi: 'hardware.memory' yeteneği verilmedi.")
        out, err = vm_run("port_yaz8(1016, 65)\n", grants=frozenset({"console.write", "hardware.memory"}))
        self.assertEqual(err, "İzin reddedildi: 'hardware.port' yeteneği verilmedi.")

    def test_random_bytes_round_trip(self):
        rng = random.Random(92)
        for _ in range(6):
            lines = []
            for _ in range(25):
                width = rng.choice([8, 16, 32])
                address = rng.randint(0, (1 << 24) - 4)
                value = rng.randint(0, (1 << width) - 1)
                lines += [f"bellek_yaz{width}({address}, {value})", f"yazdır(bellek_oku{width}({address}))",
                          f"yazdır(bellek_oku8({address}))", f"yazdır(bellek_oku16({address}))"]
            both(self, "\n".join(lines) + "\n")


class Bytes(unittest.TestCase):
    def test_bytes_of_text_and_code_points(self):
        out, err = both(self, 'yazdır(bayt_say("aç€😀"))\nyazdır(bayt_al("aç€😀", 0))\nyazdır(bayt_al("aç€😀", 1))\nyazdır(bayt_al("aç€😀", 9))\n'
                              'yazdır(kod_metin(65) + kod_metin(231) + kod_metin(8364) + kod_metin(128512))\n'
                              'yazdır(bayt_say(kod_metin(128512)))\nyazdır(uzunluk(kod_metin(128512)))\n')
        self.assertEqual(out[:4], ["10", "97", "195", "128"])
        for src in ['yazdır(bayt_al("abc", 3))\n', 'yazdır(bayt_al("abc", 0 - 1))\n', "yazdır(kod_metin(1114112))\n",
                    "yazdır(kod_metin(55296))\n", "yazdır(kod_metin(57343))\n", "yazdır(kod_metin(0 - 1))\n",
                    "yazdır(kod_metin(55295))\nyazdır(kod_metin(57344))\n"]:
            both(self, src)

    def test_every_code_point_class(self):
        for code in [0, 1, 127, 128, 2047, 2048, 55295, 57344, 65535, 65536, 1114111]:
            both(self, f"değişken t = kod_metin({code})\nyazdır(bayt_say(t))\nyazdır(uzunluk(t))\nyazdır(bayt_al(t, 0))\n"
                       f"yazdır(bayt_al(t, bayt_say(t) - 1))\n")

    def test_no_permission_needed(self):
        self.assertEqual(vm_run('yazdır(bayt_say("x"))\n', grants=frozenset({"console.write"})), (["1"], None))


class Literals(unittest.TestCase):
    def test_hex_and_binary(self):
        self.assertEqual(vm_run("yazdır(0xFF)\nyazdır(0XB8000)\nyazdır(0b1010)\nyazdır(0xff + 0B1)\nyazdır(1e3)\nyazdır(0)\n"),
                         (["255", "753664", "10", "256", "1000.0", "0"], None))

    def test_the_decision_example_runs(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parent.parent / "docs" / "decisions" / "0034-hardware-access.md").read_text(encoding="utf-8")
        block = text.split("```\n")[1]
        machine = Machine()
        out, err = vm_run(block, machine)
        self.assertEqual((out, err), (["1864", "H"], None))
        self.assertEqual(machine.serial_text(), "H")
        self.assertEqual(machine.screen()[0][0], "H")


class Ports(unittest.TestCase):
    def test_serial_keyboard_and_screen_on_the_simulated_machine(self):
        machine = Machine()
        machine.keys = [0x1E, 0x30]
        src = ("yazdır(port_oku8(100))\nport_yaz8(1016, 72)\nport_yaz8(1016, 105)\nyazdır(port_oku8(100))\nyazdır(port_oku8(96))\n"
               "yazdır(port_oku8(96))\nyazdır(port_oku8(100))\nyazdır(port_oku8(1021))\nbellek_yaz8(753664, 79)\nbellek_yaz8(753728, 75)\n"
               "port_yaz16(2000, 513)\n")
        out, err = vm_run(src, machine)
        self.assertEqual((out, err), (["1", "1", "30", "48", "0", "96"], None))
        self.assertEqual(machine.serial_text(), "Hi")
        self.assertEqual(machine.port_log, [(2000, 2, 513)])
        self.assertEqual(machine.screen()[0][0], "O")
        self.assertEqual(machine.screen()[0][32], "K")

    def test_port_range(self):
        for src in ["port_yaz8(65536, 1)\n", "yazdır(port_oku8(0 - 1))\n", "port_yaz8(5, 256)\n", "port_yaz16(5, 65536)\n"]:
            self.assertIsNotNone(vm_run(src)[1], src)

    def test_hosted_native_refuses_ports(self):
        if not HAVE:
            self.skipTest("no 32-bit programs here")
        with self.assertRaises(X86Error):
            run_x86(lower_statements(load_program("port_yaz8(1016, 65)\n")), GRANT, lambda s: None)

    def test_other_engines_say_why(self):
        for engine in ("interp",):
            with self.assertRaises(CANError) as ctx:
                run_program("yazdır(bellek_oku8(0))\n", grants=GRANT, output=lambda s: None, engine=engine)
            self.assertIn("donanım", str(ctx.exception))

    def test_capabilities_are_known(self):
        self.assertTrue({"hardware.memory", "hardware.port"} <= KNOWN_CAPABILITIES)

    def test_a_value_cannot_be_used_from_a_write(self):
        with self.assertRaises(CANError):
            lower_statements(load_program("değişken x = bellek_yaz8(1, 2)\n"))


if __name__ == "__main__":
    unittest.main()
