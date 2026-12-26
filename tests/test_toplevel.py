import unittest

from can.bytecode import VM, compile_module
from can.ir import IREvaluator, IRRuntimeError, dumps, loads
from can.lower import TOPLEVEL, LowerError, lower_source
from can.runtime import Interpreter

SCRIPT = """
fn kare(x: tam): tam
    return x * x
end
let toplam = 0
let i = 0
while i < 4
    toplam = toplam + kare(i)
    i = i + 1
end
yazdır(toplam)
if toplam > 10
    yazdır("büyük")
else
    yazdır("küçük")
end
"""

TEXTS = """
let ad = "Ada"
let selam = "Merhaba " + ad
yazdır(selam)
yazdır(uzunluk(selam))
"""


def interp_out(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def run_toplevel(src, granted=frozenset({"console.write"})):
    module = lower_source(src)
    evaluator = IREvaluator(module, granted=granted)
    evaluator.call(TOPLEVEL, [])
    vm = VM(compile_module(module), granted=granted)
    vm.call(TOPLEVEL, [])
    return evaluator.printed, vm.printed


class TopLevelTests(unittest.TestCase):
    def test_script_output_matches_interpreter(self):
        expected = interp_out(SCRIPT)
        self.assertEqual(expected, ["14", "büyük"])
        ir_out, vm_out = run_toplevel(SCRIPT)
        self.assertEqual(ir_out, expected)
        self.assertEqual(vm_out, expected)

    def test_text_script_matches_interpreter(self):
        expected = interp_out(TEXTS)
        ir_out, vm_out = run_toplevel(TEXTS)
        self.assertEqual(ir_out, expected)
        self.assertEqual(vm_out, expected)

    def test_print_denied_without_grant(self):
        module = lower_source('yazdır("x")\n')
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            IREvaluator(module).call(TOPLEVEL, [])

    def test_empty_program_lowers_to_empty_entry(self):
        module = lower_source("")
        self.assertEqual(IREvaluator(module).call(TOPLEVEL, []), None)

    def test_serialized_script_runs(self):
        module = loads(dumps(lower_source(SCRIPT)))
        evaluator = IREvaluator(module, granted={"console.write"})
        evaluator.call(TOPLEVEL, [])
        self.assertEqual(evaluator.printed, ["14", "büyük"])


class TopLevelRejectTests(unittest.TestCase):
    def test_call_before_definition_rejected(self):
        src = 'yazdır(f(1))\nfn f(x: tam): tam\n return x\nend\n'
        with self.assertRaisesRegex(LowerError, "çağrıdan önce"):
            lower_source(src)

    def test_function_cannot_read_globals(self):
        # IR has no global access from functions; only literal, never-assigned lets are inlined as constants (0035)
        src = "let g = 2 + 3\nfn f(): tam\n return g\nend\n"
        with self.assertRaisesRegex(LowerError, "Tanımsız değişken"):
            lower_source(src)

    def test_reserved_name(self):
        with self.assertRaisesRegex(LowerError, "Ayrılmış"):
            lower_source(f"fn {TOPLEVEL}()\nend\n")

    def test_top_level_return_rejected(self):
        with self.assertRaises(LowerError):
            lower_source("let x = 1\ndöndür x\n")


if __name__ == "__main__":
    unittest.main()
