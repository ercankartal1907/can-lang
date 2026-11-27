import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.engine import run_program
from can.errors import CANError

ROOT = Path(__file__).resolve().parent.parent
GRANTS = frozenset({"console.write"})


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "lib.can").write_text("fn topla(a: tam, b: tam): tam\n return a + b\nend\n", encoding="utf-8")
        (self.dir / "main.can").write_text('içe_aktar "lib.can"\nyazdır(topla(2, 3))\n', encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_main(self, engine="auto", name="main.can", grants=GRANTS):
        out = []
        source = (self.dir / name).read_text(encoding="utf-8")
        run_program(source, grants, str(self.dir / ".can_sandbox"), out.append, engine=engine, root=self.dir)
        return out

    def write(self, name, text):
        (self.dir / name).write_text(text, encoding="utf-8")

    def test_import_brings_in_functions(self):
        self.assertEqual(self.run_main(), ["5"])

    def test_both_engines_agree(self):
        self.assertEqual(self.run_main("interp"), self.run_main("vm"))

    def test_importing_the_same_file_twice_is_fine(self):
        self.write("main.can", 'import "lib.can"\nimport "lib.can"\nyazdır(topla(1, 1))\n')
        self.assertEqual(self.run_main(), ["2"])

    def test_top_level_code_in_an_imported_file_is_an_error(self):
        self.write("lib.can", 'yazdır("yan etki")\nfn topla(a: tam, b: tam): tam\n return a + b\nend\n')
        with self.assertRaisesRegex(CANError, "üst düzey kod"):
            self.run_main()

    def test_cycles_are_an_error(self):
        self.write("a.can", 'import "b.can"\nfn a(): tam\n return 1\nend\n')
        self.write("b.can", 'import "a.can"\nfn b(): tam\n return 2\nend\n')
        self.write("main.can", 'import "a.can"\nyazdır(a())\n')
        with self.assertRaisesRegex(CANError, "döngüsel"):
            self.run_main()

    def test_paths_must_stay_inside_the_project(self):
        self.write("main.can", 'import "../escape.can"\n')
        with self.assertRaisesRegex(CANError, "dışına çıkıyor|bir .can dosyası"):
            self.run_main()

    def test_missing_import(self):
        self.write("main.can", 'import "yok.can"\n')
        with self.assertRaisesRegex(CANError, "bulunamadı"):
            self.run_main()

    def test_duplicate_function_across_files(self):
        self.write("main.can", 'import "lib.can"\nfn topla(a: tam, b: tam): tam\n return 0\nend\nyazdır(topla(1, 2))\n')
        with self.assertRaisesRegex(CANError, "iki kez tanımlı"):
            self.run_main()

    def test_import_without_a_project_root_is_refused(self):
        with self.assertRaisesRegex(CANError, "proje kökü gerekli"):
            run_program('import "lib.can"\n', GRANTS, ".can_sandbox_unused", [].append, engine="interp")

    def test_cli_runs_a_project_with_imports(self):
        project = self.dir / "demo.canproj"
        project.write_text('{"format": "canproj-v1", "name": "demo", "version": "1", "entry": "main.can"}',
                           encoding="utf-8")
        result = subprocess.run([sys.executable, "-m", "can", str(project), "--allow", ""], cwd=ROOT,
                                capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), "5")


if __name__ == "__main__":
    unittest.main()
