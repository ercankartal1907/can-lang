import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.engine import run_program, try_lower
from can.errors import CANError
from can.lower import LowerError

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
GRANTS = frozenset({"console.write", "filesystem.read", "filesystem.write", "filesystem.list"})

# 0.16.0: parameter and return types are inferred from call sites, so every shipped example lowers.
LOWERABLE = {"can_features.can", "filesystem_demo.can", "hello_en.can", "merhaba_tr.can", "security_demo.can"}
INTERPRETER_ONLY = set()


def run(source, engine, sandbox):
    out = []
    ran = run_program(source, GRANTS, sandbox, out.append, engine=engine)
    return ran, out


class EngineSelectionTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = Path(tempfile.mkdtemp())
        (self.sandbox / "hello.txt").write_text("selam", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.sandbox, ignore_errors=True)

    def test_auto_picks_vm_for_lowerable_examples(self):
        for name in LOWERABLE:
            with self.subTest(example=name):
                ran, _ = run((EXAMPLES / name).read_text(encoding="utf-8"), "auto", self.sandbox)
                self.assertEqual(ran, "vm")

    def test_auto_falls_back_for_interpreter_only_examples(self):
        for name in INTERPRETER_ONLY:
            with self.subTest(example=name):
                ran, _ = run((EXAMPLES / name).read_text(encoding="utf-8"), "auto", self.sandbox)
                self.assertEqual(ran, "interp")

    def test_both_engines_print_the_same_for_every_lowerable_example(self):
        for name in LOWERABLE:
            with self.subTest(example=name):
                source = (EXAMPLES / name).read_text(encoding="utf-8")
                _, vm_out = run(source, "vm", self.sandbox)
                _, interp_out = run(source, "interp", self.sandbox)
                self.assertEqual(vm_out, interp_out)

    def test_forced_vm_rejects_programs_outside_the_subset(self):
        source = "fn f(x)\n print(x)\nend\n"  # never called: no type can be inferred
        with self.assertRaises(LowerError):
            run_program(source, GRANTS, self.sandbox, [].append, engine="vm")

    def test_syntax_errors_are_not_hidden_by_the_fallback(self):
        bad = "fn f(:\n"
        for engine in ("auto", "interp"):
            with self.subTest(engine=engine):
                with self.assertRaises(CANError) as ctx:
                    run_program(bad, GRANTS, self.sandbox, [].append, engine=engine)
                self.assertNotIsInstance(ctx.exception, LowerError)

    def test_try_lower_is_none_outside_the_subset(self):
        self.assertIsNone(try_lower("fn f(x)\n print(x)\nend\n"))
        self.assertIsNotNone(try_lower("fn f(x: tam): tam\n return x\nend\n"))

    def test_library_default_is_strict_about_printing(self):
        module_source = 'yazdır("x")\n'
        with self.assertRaisesRegex(CANError, "İzin reddedildi"):
            run_program(module_source, frozenset(), self.sandbox, [].append, engine="vm")

    def test_cli_runs_a_file_with_each_engine(self):
        example = EXAMPLES / "can_features.can"
        outputs = []
        for engine in ("auto", "interp", "vm"):
            result = subprocess.run(
                [sys.executable, "-m", "can", str(example), "--engine", engine,
                 "--sandbox", str(self.sandbox)],
                cwd=ROOT, capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            outputs.append(result.stdout)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])
        self.assertIn("CAN is growing", outputs[0])


if __name__ == "__main__":
    unittest.main()
