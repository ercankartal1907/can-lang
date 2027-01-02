"""Disk write safety (2.17.0, decision 0125): `kaydet` must never overwrite a disk that carries a partition table; `kur EVET` is the explicit way."""
import unittest

from tests.test_apps import HAVE_NASM, _boot, emulate


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class DiskSafetyTests(unittest.TestCase):
    def windows_like_disk(self):
        d = bytearray(2048 * 512)
        d[0:4] = b"\xeb\x52\x90\x4e"                       # some boot code
        d[446 + 4] = 0x07                                 # NTFS partition
        d[510:512] = b"\x55\xaa"
        return bytes(d)

    def test_kaydet_refuses_a_disk_with_a_partition_table_and_kur_needs_evet(self):
        disk = self.windows_like_disk()
        r = _boot(["dosya a merhaba\n", "kaydet\n", "kur\n"], disk=disk)
        self.assertIn("bu disk bos degil", r["serial"])
        self.assertIn("UYARI", r["serial"])
        self.assertEqual(r["disk"], disk)                  # nothing was written

    def test_kur_evet_prepares_the_disk_and_kaydet_then_works(self):
        disk = self.windows_like_disk()
        r = _boot(["dosya a merhaba\n", "kur EVET\n", "dosya b ikinci\n", "kaydet\n"], disk=disk)
        self.assertIn("hazir: bu disk artik", r["serial"])
        self.assertEqual(r["disk"][:4], b"FNAC")           # "CANF" header, little endian
        self.assertIn("kaydedildi", r["serial"])

    def test_a_blank_disk_still_works(self):
        r = _boot(["dosya a merhaba\n", "kaydet\n"], disk=bytes(2048 * 512))
        self.assertIn("kaydedildi", r["serial"])


if __name__ == "__main__":
    unittest.main()
