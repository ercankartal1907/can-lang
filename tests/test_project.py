import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.errors import CANError
from can.project import load_project

ROOT = Path(__file__).resolve().parent.parent


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "main.can").write_text('yazdır("merhaba")\n', encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, **fields):
        data = {"format": "canproj-v1", "name": "demo", "version": "1.0.0", "entry": "main.can"}
        data.update(fields)
        path = self.dir / "demo.canproj"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_valid_project_loads(self):
        project = load_project(self.write(permissions=["filesystem.read"]))
        self.assertEqual(project.name, "demo")
        self.assertEqual(project.entry, (self.dir / "main.can").resolve())
        self.assertEqual(project.permissions, frozenset({"filesystem.read"}))

    def test_entry_must_stay_inside_the_project(self):
        with self.assertRaisesRegex(CANError, "dışına çıkıyor|göreli"):
            load_project(self.write(entry="../main.can"))

    def test_absolute_entry_rejected(self):
        with self.assertRaisesRegex(CANError, "göreli"):
            load_project(self.write(entry=str(self.dir / "main.can")))

    def test_sandbox_must_stay_inside_the_project(self):
        with self.assertRaisesRegex(CANError, "göreli|dışına"):
            load_project(self.write(sandbox="../elsewhere"))

    def test_unknown_permission_rejected(self):
        with self.assertRaisesRegex(CANError, "Bilinmeyen izin"):
            load_project(self.write(permissions=["root.access"]))

    def test_unknown_field_and_wrong_format_rejected(self):
        with self.assertRaisesRegex(CANError, "Bilinmeyen proje alanı"):
            load_project(self.write(surprise=1))
        with self.assertRaisesRegex(CANError, "Desteklenmeyen proje biçimi"):
            load_project(self.write(format="other"))

    def test_missing_entry_file(self):
        with self.assertRaisesRegex(CANError, "bulunamadı"):
            load_project(self.write(entry="yok.can"))

    def test_run_warns_about_requested_but_ungranted_permissions(self):
        path = self.write(permissions=["filesystem.read"])
        result = subprocess.run([sys.executable, "-m", "can", str(path)], cwd=ROOT,
                                capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("merhaba", result.stdout)
        self.assertIn("'filesystem.read' istiyor", result.stderr)

    def test_compile_accepts_a_project(self):
        path = self.write()
        out = self.dir / "demo.canbc"
        result = subprocess.run([sys.executable, "-m", "can", "compile", str(path), "-o", str(out)],
                                cwd=ROOT, capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(out.read_bytes()[:4], b"CANB")


if __name__ == "__main__":
    unittest.main()
