"""Windows pipes use the locale code page (for example cp1254). The CLI must not crash
on characters that code page cannot show (0.33.0)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ConsoleEncodingTests(unittest.TestCase):
    def test_cli_survives_a_legacy_code_page_on_a_pipe(self):
        temp = Path(tempfile.mkdtemp())
        try:
            program = temp / "p.can"
            program.write_text('yazdır("çalışıyor 🙂")\n', encoding="utf-8")
            env = dict(os.environ, PYTHONIOENCODING="cp1254")
            result = subprocess.run([sys.executable, "-m", "can", str(program)], cwd=ROOT,
                                    capture_output=True, env=env, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr.decode("cp1254", "replace"))
            self.assertTrue(result.stdout.strip(), "the program printed nothing")
        finally:
            import shutil
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
