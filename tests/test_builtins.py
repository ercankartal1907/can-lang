import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import LowerError, lower_source
from can.runtime import Interpreter


def run_program(src, name, args):
    module = lower_source(src)
    evaluator = IREvaluator(module, granted={"console.write"})
    value = evaluator.call(name, args)
    vm = VM(compile_module(module), granted={"console.write"})
    return value, evaluator.printed, vm.call(name, args), vm.printed


def interp_output(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


CONVERSIONS = """
fn metne(x: tam): metin
    return metin_yap(x)
end
fn tam_den(s: metin): tam
    return tam_sayı(s)
end
fn ondalik_den(s: metin): ondalık
    return ondalık_sayı(s)
end
fn sayiya(x: ondalık): tam
    return to_int(x)
end
fn tip(x: tam): metin
    return tür(x)
end
fn goster()
    yazdır(metin_yap(3.5))
    yazdır(metin_yap(true))
    yazdır(metin_yap([1, 2]))
    yazdır(to_float(3))
    yazdır(to_int(true))
    yazdır(type_of([1]))
    yazdır(tür(2.0))
end
"""


class BuiltinTests(unittest.TestCase):
    def test_conversions_match_interpreter(self):
        cases = [("metne", [42], "42"), ("tam_den", ["-17"], -17),
                 ("ondalik_den", ["2.5"], 2.5), ("sayiya", [3.9], 3), ("tip", [1], "int")]
        for name, args, expected in cases:
            with self.subTest(fn=name):
                value, _, vm_value, _ = run_program(CONVERSIONS, name, args)
                self.assertEqual(value, expected)
                self.assertEqual(vm_value, expected)

    def test_printing_matches_interpreter(self):
        expected = interp_output(CONVERSIONS + "\ngoster()")
        _, printed, _, vm_printed = run_program(CONVERSIONS, "goster", [])
        self.assertEqual(printed, expected)
        self.assertEqual(vm_printed, expected)

    def test_type_of_is_folded_to_a_constant(self):
        module = lower_source(CONVERSIONS)
        goster = next(f for f in module.functions if f.name == "goster")
        ops = [i.opcode for b in goster.blocks for i in b.instructions]
        self.assertNotIn("type_of", ops)  # tür never reaches the IR as an operation

    def test_bad_numeric_text_traps_in_ir_vm_and_interpreter(self):
        with self.assertRaisesRegex(IRRuntimeError, "dönüştürülemedi"):
            IREvaluator(lower_source(CONVERSIONS)).call("tam_den", ["abc"])
        with self.assertRaises(IRRuntimeError):
            VM(compile_module(lower_source(CONVERSIONS))).call("tam_den", ["1.5"])
        with self.assertRaises(CANError):
            Interpreter().run('print(tam_sayı("abc"))')

    def test_non_finite_float_rejected(self):
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_source(CONVERSIONS)).call("ondalik_den", ["1e999"])

    def test_numeric_text_length_bound(self):
        with self.assertRaisesRegex(IRRuntimeError, "sınırı"):
            IREvaluator(lower_source(CONVERSIONS)).call("tam_den", ["1" * 200])

    def test_builtin_argument_checks_at_lowering(self):
        with self.assertRaisesRegex(LowerError, "1 argüman"):
            lower_source("fn f(): metin\n return metin_yap()\nend\n")
        with self.assertRaisesRegex(LowerError, "dönüştürülemez"):
            lower_source("fn f(xs: liste[tam]): tam\n return tam_sayı(xs)\nend\n")


if __name__ == "__main__":
    unittest.main()
