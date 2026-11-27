import tempfile
import unittest
from pathlib import Path

from can.runtime import Interpreter, CANError
from can.security import SecurityPolicy


class FileSystemCapabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "sandbox"
        self.root.mkdir()
        self.out = []

    def tearDown(self):
        self.temp.cleanup()

    def vm(self, grants=(), max_file_bytes=128):
        policy = SecurityPolicy(granted_capabilities=frozenset(grants))
        return Interpreter(output=self.out.append, policy=policy,
                           filesystem_root=self.root, max_file_bytes=max_file_bytes)

    def test_write_denied_by_default(self):
        with self.assertRaisesRegex(CANError, "filesystem.write"):
            self.vm().run('dosya_yaz("a.txt", "selam")')

    def test_read_denied_by_default(self):
        (self.root / "a.txt").write_text("selam", encoding="utf-8")
        with self.assertRaisesRegex(CANError, "filesystem.read"):
            self.vm().run('yazdır(dosya_oku("a.txt"))')

    def test_permission_error_keeps_its_own_message(self):
        with self.assertRaises(CANError) as ctx:
            self.vm().run('dosya_yaz("a.txt", "x")')
        self.assertIn("İzin reddedildi", str(ctx.exception))
        self.assertNotIn("dönüştürme", str(ctx.exception))

    def test_write_and_read_with_grants(self):
        vm = self.vm({"filesystem.write", "filesystem.read"})
        vm.run('dosya_yaz("a.txt", "Merhaba CAN")\nyazdır(dosya_oku("a.txt"))')
        self.assertEqual(self.out, ["Merhaba CAN"])

    def test_english_aliases(self):
        vm = self.vm({"filesystem.write", "filesystem.read"})
        vm.run('write_text("a.txt", "hello")\nprint(read_text("a.txt"))')
        self.assertEqual(self.out, ["hello"])

    def test_parent_traversal_rejected(self):
        with self.assertRaisesRegex(CANError, r"\.\."):
            self.vm({"filesystem.write"}).run('write_text("../outside.txt", "x")')

    def test_absolute_and_windows_drive_paths_rejected(self):
        vm = self.vm({"filesystem.write"})
        with self.assertRaises(CANError):
            vm.run('write_text("/tmp/outside.txt", "x")')
        with self.assertRaises(CANError):
            vm.run('write_text("C:\\\\temp\\\\outside.txt", "x")')

    def test_symlink_rejected(self):
        outside = Path(self.temp.name) / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        link = self.root / "escape.txt"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Bu ortam sembolik bağlantı oluşturmayı desteklemiyor.")
        with self.assertRaisesRegex(CANError, "Sembolik"):
            self.vm({"filesystem.read"}).run('print(read_text("escape.txt"))')

    def test_file_size_limit(self):
        with self.assertRaisesRegex(CANError, "boyutu"):
            self.vm({"filesystem.write"}, max_file_bytes=3).run('write_text("a.txt", "four")')

    def test_directory_listing_requires_capability(self):
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(CANError, "filesystem.list"):
            self.vm().run('print(list_directory())')

    def test_directory_listing_with_capability(self):
        (self.root / "b.txt").write_text("x", encoding="utf-8")
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        self.vm({"filesystem.list"}).run('print(list_directory())')
        self.assertEqual(self.out, ["['a.txt', 'b.txt']"])

    def test_missing_parent_is_not_created_implicitly(self):
        with self.assertRaisesRegex(CANError, "klasör mevcut değil"):
            self.vm({"filesystem.write"}).run('write_text("newdir/a.txt", "x")')
        self.assertFalse((self.root / "newdir").exists())

    def test_invalid_utf8_is_rejected(self):
        (self.root / "binary.dat").write_bytes(b"\xff\xfe")
        with self.assertRaisesRegex(CANError, "UTF-8"):
            self.vm({"filesystem.read"}).run('print(read_text("binary.dat"))')

    def test_hard_link_to_outside_file_is_rejected(self):
        outside = Path(self.temp.name) / "outside-hardlink.txt"
        outside.write_text("private", encoding="utf-8")
        link = self.root / "linked.txt"
        try:
            link.hardlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Bu ortam hard link oluşturmayı desteklemiyor.")
        with self.assertRaisesRegex(CANError, "bağlantılı"):
            self.vm({"filesystem.read"}).run('print(read_text("linked.txt"))')


if __name__ == "__main__":
    unittest.main()
