"""Internal-disk installer (2.18.0, decision 0126): refuses Windows disks without writing a byte, writes BIOS + UEFI boot
data and the kernel to a blank disk, verifies it, and the installed disk boots (v86) and keeps its files."""
import struct
import subprocess
import sys
import unittest
from pathlib import Path

from can.native import emulate
from can.native import uefi
from tests.test_apps import _image, _IMAGE

ROOT = Path(__file__).resolve().parent.parent
MB = 70
SECTORS = MB * 2048


def mbr_disk(tur, boyut=SECTORS):
    d = bytearray(boyut * 512)
    d[0:4] = b"\xeb\x52\x90\x4e"
    d[446 + 4] = tur
    d[446 + 8:446 + 12] = (2048).to_bytes(4, "little")
    d[446 + 12:446 + 16] = (boyut - 2048).to_bytes(4, "little")
    d[510:512] = b"\x55\xaa"
    return bytes(d)


def gpt_disk(guid_le):
    d = bytearray(SECTORS * 512)
    d[446 + 4] = 0xEE
    d[510:512] = b"\x55\xaa"
    h = 512
    d[h:h + 8] = b"EFI PART"
    d[h + 72:h + 80] = (2).to_bytes(8, "little")
    d[h + 80:h + 84] = (128).to_bytes(4, "little")
    d[h + 84:h + 88] = (128).to_bytes(4, "little")
    e = 1024
    d[e:e + 16] = guid_le
    d[e + 16:e + 32] = bytes(range(1, 17))
    return bytes(d)


MS_BASIC = bytes.fromhex("A2A0D0EBE5B9334487C068B6B72699C7")
LINUX_FS = bytes.fromhex("AF3DC60F838472478E793D69D8477DE4")


def run(disk, komutlar, until, seconds=120):
    _image()
    keys = [(300, komutlar[0], "can>")] + [(250, k, "") for k in komutlar[1:]]
    return emulate.boot(_IMAGE[0], seconds=seconds, keys=keys, until=until, disk=disk)


@unittest.skipUnless(emulate.available(), "the v86 emulator is not available")
class InstallerRefusalTests(unittest.TestCase):
    def check_refused(self, disk):
        r = run(disk, ["kurulum\n", "kurulum EVET\n", f"kurulum EVET {MB}\n", "yanki bitis\n"], "\nbitis\n")
        self.assertIn("REDDEDILDI", r["serial"])
        self.assertNotIn("Kuruluyor", r["serial"])
        self.assertEqual(r["disk"], disk)                  # not one byte written

    def test_ntfs_mbr_disk_is_refused_even_with_the_size_typed(self):
        self.check_refused(mbr_disk(0x07))

    def test_fat32_and_recovery_types_are_refused(self):
        self.check_refused(mbr_disk(0x27))

    def test_gpt_with_microsoft_basic_data_is_refused(self):
        self.check_refused(gpt_disk(MS_BASIC))


@unittest.skipUnless(emulate.available(), "the v86 emulator is not available")
class InstallerUnknownDiskTests(unittest.TestCase):
    def test_unknown_disk_needs_its_size_and_nothing_is_written_without_it(self):
        disk = mbr_disk(0x83)
        r = run(disk, ["kurulum\n", "kurulum EVET\n", "kurulum EVET 5\n", "yanki bitis\n"], "\nbitis\n")
        self.assertIn("bos DEGIL", r["serial"])
        self.assertIn(f"kurulum EVET {MB}", r["serial"])
        self.assertNotIn("Kuruluyor", r["serial"])
        self.assertEqual(r["disk"], disk)


@unittest.skipUnless(emulate.available() and uefi.available(), "v86, clang, lld-link or nasm is not available")
class InstallerInstallTests(unittest.TestCase):
    def test_generated_data_is_current(self):
        self.assertEqual(subprocess.run([sys.executable, str(ROOT / "tools" / "kurulum_veri_uret.py"), "--denetle"], cwd=ROOT).returncode, 0)

    def test_install_on_a_blank_disk_boots_and_keeps_files(self):
        blank = bytes(SECTORS * 512)
        r = run(blank, ["dosya a merhaba\n", "kurulum\n", "kurulum EVET\n", "kaydet\n", "yanki bitis\n"], "\nbitis\n", seconds=900)
        out = r["serial"]
        self.assertIn("durum: BOS disk", out)
        self.assertIn("kurulum tamam", out)
        self.assertIn("kaydedildi", out)
        disk = r["disk"]
        self.assertEqual(disk[510:512], b"\x55\xaa")
        self.assertEqual(disk[446 + 4], 0xEF)
        # the kernel on the disk is the running kernel, byte for byte
        kernel = _IMAGE[0][512:512 + 900000]
        self.assertEqual(disk[64 * 512:64 * 512 + len(kernel)], kernel)
        # the EFI file holds the same kernel at the slot
        layout = (ROOT / "kernel" / "kurulum_veri.can").read_text(encoding="utf-8")
        slot = int(layout.split("let KV_YUVA_LBA = ")[1].splitlines()[0]) * 512
        self.assertEqual(disk[slot:slot + len(kernel)], kernel)
        self.assertEqual(disk[4096 * 512 + 3:4096 * 512 + 11], b"CAN OS  ")
        # the stored files are behind the EFI partition (sector 20480), not at sector 0
        self.assertEqual(disk[20480 * 512:20480 * 512 + 4], b"FNAC")
        # boot the installed disk like a PC does (BIOS path) and read the file back
        r2 = emulate.boot(disk, seconds=120, hd=True, keys=[(3000, "", ""), (250, "goster a\n", ""), (800, "", "")], until="merhaba")
        self.assertIn("merhaba", r2["serial"] + r2.get("screen", ""))


if __name__ == "__main__":
    unittest.main()
