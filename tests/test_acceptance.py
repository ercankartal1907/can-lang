import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
"""Acceptance tests (0.28.0): whole programs, run by every path the user can take.

For each program in examples/acceptance: the interpreter, the engine chosen by
`auto`, and the compiled bytecode (encode, decode with verification, VM) must all
print the expected lines. A program with an error must report the error's line.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.lower import TOPLEVEL, lower_statements

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / "examples" / "acceptance"
PROGRAMS = ["fibonacci", "sirala", "birlestir", "dosya", "ic_ice_fonksiyonlar", "for_dongusu", "kayit", "sonuc", "bayt", "liste_ic_ice", "sozluk", "wasm_sayisal", "wasm_liste", "wasm_metin", "wasm_kayit", "wasm_bellek", "wasm_sozluk", "wasm_sonuc", "wasm_metin_islevleri", "wasm_esitlik", "yerel_sayisal"]


def grants_for(name):
    path = ACCEPTANCE / f"{name}.grants"
    if not path.exists():
        return frozenset({"console.write"})
    words = path.read_text(encoding="utf-8").split(":", 1)[1].split()
    return frozenset({"console.write", *words})


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.sandbox, ignore_errors=True)

    def expected(self, name):
        return (ACCEPTANCE / f"{name}.expected").read_text(encoding="utf-8").splitlines()

    def test_interpreter_auto_and_bytecode_agree_with_expected_output(self):
        for name in PROGRAMS:
            with self.subTest(program=name):
                source = (ACCEPTANCE / f"{name}.can").read_text(encoding="utf-8")
                grants = grants_for(name)
                expected = self.expected(name)

                interp_out = []
                run_program(source, grants, str(self.sandbox / "i"), interp_out.append, engine="interp")
                self.assertEqual(interp_out, expected)

                auto_out = []
                run_program(source, grants, str(self.sandbox / "a"), auto_out.append, engine="auto")
                self.assertEqual(auto_out, expected)

                module = lower_statements(load_program(source))
                loaded = decode(encode(compile_module(module)))
                bc_out = []
                VM(loaded, granted=grants, output=bc_out.append, sandbox=str(self.sandbox / "b")).call(TOPLEVEL, [])
                self.assertEqual(bc_out, expected)

    def test_wasm_back_end_prints_the_expected_lines(self):
        for name in ("wasm_sayisal", "wasm_liste", "wasm_metin", "wasm_kayit", "wasm_bellek", "wasm_sozluk", "wasm_sonuc", "wasm_metin_islevleri", "wasm_esitlik"):
            source = (ACCEPTANCE / f"{name}.can").read_text(encoding="utf-8")
            out = []
            ran = run_program(source, frozenset({"console.write"}), str(self.sandbox), out.append, engine="wasm")
            self.assertEqual(ran, "wasm")
            self.assertEqual(out, self.expected(name))

    def test_native_back_end_prints_the_expected_lines(self):
        from can.native.x86 import run_x86
        try:
            run_x86(lower_statements(load_program("yazdır(1)\n")), frozenset({"console.write"}), lambda s: None)
        except Exception:
            self.skipTest("nasm, ld or 32-bit programs are not available")
        out = []
        run_program((ACCEPTANCE / "yerel_sayisal.can").read_text(encoding="utf-8"), frozenset({"console.write"}),
                    str(self.sandbox), out.append, engine="native")
        self.assertEqual(out, self.expected("yerel_sayisal"))

    def test_program_outside_the_lowered_subset_falls_back_to_the_interpreter(self):
        from can.errors import CANError as _CANError  # noqa: F401
        from can.lower import LowerError
        source = (ACCEPTANCE / "geri_donus_yorumlayici.can").read_text(encoding="utf-8")
        with self.assertRaises(LowerError):
            lower_statements(load_program(source))
        out = []
        ran = run_program(source, frozenset({"console.write"}), str(self.sandbox), out.append, engine="auto")
        self.assertEqual(ran, "interp")
        self.assertEqual(out, (ACCEPTANCE / "geri_donus_yorumlayici.expected").read_text(encoding="utf-8").splitlines())

    def test_program_outside_the_lowered_subset_falls_back_to_the_interpreter(self):
        from can.lower import LowerError
        source = (ACCEPTANCE / "geri_donus_yorumlayici.can").read_text(encoding="utf-8")
        with self.assertRaises(LowerError):
            lower_statements(load_program(source))
        out = []
        ran = run_program(source, frozenset({"console.write"}), str(self.sandbox), out.append, engine="auto")
        self.assertEqual(ran, "interp")
        self.assertEqual(out, (ACCEPTANCE / "geri_donus_yorumlayici.expected").read_text(encoding="utf-8").splitlines())

    def test_error_reports_its_line(self):
        source = (ACCEPTANCE / "hata.can").read_text(encoding="utf-8")
        with self.assertRaises(CANError) as ctx:
            run_program(source, frozenset({"console.write"}), str(self.sandbox), [].append, engine="auto")
        self.assertIn("4. satır", str(ctx.exception))

    def test_project_with_file_round_trip_and_imports(self):
        # the project writes into its own sandbox, so run a copy in a temporary directory
        copy = self.sandbox / "proje2"
        shutil.copytree(ACCEPTANCE / "proje2", copy)
        result = subprocess.run(
            [sys.executable, "-m", "can", str(copy / "demo.canproj"), "--allow", "filesystem.read,filesystem.write"],
            cwd=ROOT, capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), (ACCEPTANCE / "proje2" / "expected.txt").read_text(encoding="utf-8").splitlines())

    def test_project_runs_through_the_cli(self):
        project = ACCEPTANCE / "proje" / "demo.canproj"
        result = subprocess.run([sys.executable, "-m", "can", str(project)], cwd=ROOT,
                                capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), (ACCEPTANCE / "proje" / "expected.txt").read_text(encoding="utf-8").splitlines())


if __name__ == "__main__":
    unittest.main()
