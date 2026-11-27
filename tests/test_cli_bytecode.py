import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "can_features.can"


def can(*args):
    return subprocess.run([sys.executable, "-m", "can", *args], cwd=ROOT,
                          capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)


class CliBytecodeTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.bc = self.dir / "features.canbc"

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_compile_writes_a_canb_file(self):
        result = can("compile", str(EXAMPLE), "-o", str(self.bc))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.bc.read_bytes()[:4], b"CANB")

    def test_running_the_bytecode_matches_running_the_source(self):
        can("compile", str(EXAMPLE), "-o", str(self.bc))
        from_bytecode = can(str(self.bc))
        from_source = can(str(EXAMPLE), "--engine", "vm")
        self.assertEqual(from_bytecode.returncode, 0, from_bytecode.stderr)
        self.assertEqual(from_bytecode.stdout, from_source.stdout)
        self.assertIn("CAN is growing", from_bytecode.stdout)

    def test_compile_refuses_programs_outside_the_subset(self):
        bad = self.dir / "bad.can"
        bad.write_text("fn f(x)\n print(x)\nend\n", encoding="utf-8")
        result = can("compile", str(bad), "-o", str(self.bc))
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.bc.exists())

    def test_corrupted_bytecode_is_refused(self):
        can("compile", str(EXAMPLE), "-o", str(self.bc))
        data = bytearray(self.bc.read_bytes())
        data[-1] ^= 0xFF
        data[0] = ord("X")
        self.bc.write_bytes(bytes(data))
        result = can(str(self.bc))
        self.assertEqual(result.returncode, 1)
        self.assertIn("CAN Hatası", result.stdout)


if __name__ == "__main__":
    unittest.main()
