"""ACPI shutdown/reset (2.9.0, decision 0107): kernel/acpi.can finds RSDP -> RSDT -> FADT -> DSDT _S5_ in Unicorn with fake tables."""
import struct
import unittest
from pathlib import Path

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_INSN, UC_PROT_ALL
    from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT
    HAVE_UNICORN = True
except ImportError:
    HAVE_UNICORN = False

from can.cli import _load_module
from can.native.bare import build_kernel
from tests.test_apps import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})


def tables(rsdp_at, s5=(7, 5)):
    mem = {}
    mem[rsdp_at] = b"RSD PTR " + bytes(8) + struct.pack("<I", 0x7000) + bytes(16)
    mem[0x7000] = b"RSDT" + struct.pack("<I", 36 + 8) + bytes(28) + struct.pack("<II", 0x7050, 0x7100)
    mem[0x7050] = b"APIC" + struct.pack("<I", 44) + bytes(36)
    fadt = bytearray(244)
    fadt[0:4] = b"FACP"
    fadt[4:8] = struct.pack("<I", 244)
    fadt[40:44] = struct.pack("<I", 0x7400)
    fadt[48:52] = struct.pack("<I", 0xB2)
    fadt[52] = 0xA0
    fadt[64:68] = struct.pack("<I", 0x604)
    fadt[112:116] = struct.pack("<I", 0x400)
    fadt[116] = 1
    fadt[120:124] = struct.pack("<I", 0xCF9)
    fadt[128] = 6
    mem[0x7100] = bytes(fadt)
    aml = bytes(36) + b"\x08_S5_\x12\x0a\x04\x0a" + bytes([s5[0]]) + b"\x0a" + bytes([s5[1]]) + b"\x00\x00"
    mem[0x7400] = b"DSDT" + struct.pack("<I", 36 + len(aml) - 36 + 8) + aml[8:] + bytes(8)
    return mem


def run(rsdp_at, hint=False):
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0, 0x1000000, UC_PROT_ALL)
    outs, serial = [], bytearray()
    for addr, data in tables(rsdp_at).items():
        uc.mem_write(addr, data)
    if hint:
        uc.mem_write(0x51C, struct.pack("<I", rsdp_at))

    def _in(uc, port, size, user):
        if port == 0x3FD: return 0x20
        if port == 0x604: return 1
        return 0xFF if size == 1 else 0xFFFF if size == 2 else 0xFFFFFFFF

    def _out(uc, port, size, value, user):
        if port == 0x3F8: serial.append(value & 255)
        else: outs.append((port, size, value))

    uc.hook_add(UC_HOOK_INSN, _in, None, 1, 0, UC_X86_INS_IN)
    uc.hook_add(UC_HOOK_INSN, _out, None, 1, 0, UC_X86_INS_OUT)
    uc.mem_write(0x100000, build_kernel(_load_module(KERNEL / "ana_acpi_deneme.can", GRANTS), GRANTS))
    uc.emu_start(0x100000, 0xFFFFFFFF, count=20000000)
    return serial.decode("latin-1"), outs


@unittest.skipUnless(HAVE_UNICORN and HAVE_NASM, "unicorn or nasm is not available")
class AcpiTests(unittest.TestCase):
    def test_tables_found_and_power_off_written(self):
        text, outs = run(0xE0010)
        self.assertIn(f"rsdp {0xE0010}", text)
        self.assertIn(f"fadt {0x7100} s5 {7 + 5 * 256}", text)
        self.assertIn((0xCF9, 1, 6), outs)                            # FADT reset register
        self.assertIn((0x64, 1, 0xFE), outs)                          # keyboard-controller fallback
        self.assertIn((0x604, 2, (7 << 10) | 0x2000), outs)           # SLP_TYPa | SLP_EN
        self.assertIn("kapat-dondu", text)

    def test_rsdp_hint_from_the_loader_is_used(self):
        text, outs = run(0x300000, hint=True)                          # outside the BIOS scan range
        self.assertIn(f"rsdp {0x300000}", text)
        self.assertIn((0x604, 2, (7 << 10) | 0x2000), outs)


if __name__ == "__main__":
    unittest.main()
