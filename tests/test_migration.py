import json
import tempfile
import unittest
from pathlib import Path

from can.errors import CANError
from can.migrate import migrate_project
from can.security import validate_capability_manifest


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.src = self.base / "OMNIX_0.4"
        (self.src / "examples").mkdir(parents=True)
        (self.src / "examples" / "hello.omnix").write_text(
            'yazdır("OMNIX çalışıyor")\n', encoding="utf-8")
        (self.src / "omnix_demo.omnix").write_text("print(1)\n", encoding="utf-8")
        (self.src / ".omnix_sandbox").mkdir()
        (self.src / ".omnix_sandbox" / "notes.txt").write_text("merhaba", encoding="utf-8")
        (self.src / "omnix.permissions.json").write_text(json.dumps({
            "format": "omnix-capabilities-v1",
            "capabilities": ["filesystem.read"],
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_renames_files_and_keeps_source(self):
        dst = self.base / "CAN_0.1.0"
        report = migrate_project(self.src, dst)
        self.assertTrue((dst / "examples" / "hello.can").is_file())
        self.assertTrue((dst / "can_demo.can").is_file())
        self.assertTrue((dst / ".can_sandbox" / "notes.txt").is_file())
        self.assertTrue((dst / "can.permissions.json").is_file())
        self.assertFalse((dst / "examples" / "hello.omnix").exists())
        self.assertTrue(report.manifest_converted)
        self.assertTrue(any("hello.omnix" in w for w in report.warnings))
        # source tree is untouched
        self.assertTrue((self.src / "examples" / "hello.omnix").is_file())
        self.assertTrue((self.src / "omnix.permissions.json").is_file())

    def test_program_content_copied_byte_for_byte(self):
        dst = self.base / "out"
        migrate_project(self.src, dst)
        self.assertEqual((dst / "examples" / "hello.can").read_bytes(),
                         (self.src / "examples" / "hello.omnix").read_bytes())

    def test_manifest_format_converted_and_still_grants_nothing(self):
        dst = self.base / "out"
        migrate_project(self.src, dst)
        manifest = json.loads((dst / "can.permissions.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "can-capabilities-v1")
        self.assertEqual(manifest["capabilities"], ["filesystem.read"])
        requested = validate_capability_manifest(manifest)
        self.assertEqual(requested, frozenset({"filesystem.read"}))

    def test_refuses_existing_destination(self):
        dst = self.base / "exists"
        dst.mkdir()
        with self.assertRaisesRegex(CANError, "zaten var"):
            migrate_project(self.src, dst)

    def test_refuses_destination_inside_source(self):
        with self.assertRaisesRegex(CANError, "kaynağın içinde"):
            migrate_project(self.src, self.src / "nested")

    def test_invalid_legacy_manifest_is_rejected(self):
        (self.src / "omnix.permissions.json").write_text(json.dumps({
            "format": "omnix-capabilities-v1", "capabilities": ["root.access"],
        }), encoding="utf-8")
        with self.assertRaisesRegex(CANError, "Bilinmeyen"):
            migrate_project(self.src, self.base / "out")

    def test_missing_source(self):
        with self.assertRaisesRegex(CANError, "bulunamadı"):
            migrate_project(self.base / "nope", self.base / "out")


class ManifestFormatTests(unittest.TestCase):
    def test_new_format_accepted(self):
        self.assertEqual(validate_capability_manifest(
            {"format": "can-capabilities-v1", "capabilities": []}), frozenset())

    def test_unknown_format_rejected(self):
        from can.security import SecurityError
        with self.assertRaises(SecurityError):
            validate_capability_manifest({"format": "other-v1", "capabilities": []})


if __name__ == "__main__":
    unittest.main()
