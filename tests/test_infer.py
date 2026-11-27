import unittest

from can.bytecode import VM, compile_module
from can.ir import IREvaluator
from can.lower import TOPLEVEL, LowerError, lower_source
from can.runtime import Interpreter


def interp_out(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def vm_out(src):
    module = lower_source(src)
    vm = VM(compile_module(module), granted={"console.write"})
    vm.call(TOPLEVEL, [])
    return vm.printed


class InferenceTests(unittest.TestCase):
    def test_untyped_parameters_inferred_from_one_call_site(self):
        src = "fn add(a, b)\n return a + b\nend\nprint(add(10, 25))\n"
        self.assertEqual(vm_out(src), ["35"])
        self.assertEqual(interp_out(src), ["35"])

    def test_untyped_recursion_inferred(self):
        src = ("fn fib(n)\n if n < 2\n  return n\n end\n return fib(n - 1) + fib(n - 2)\nend\n"
               "print(fib(12))\n")
        self.assertEqual(vm_out(src), ["144"])
        self.assertEqual(interp_out(src), ["144"])

    def test_list_parameter_inferred_from_a_literal(self):
        src = ("fn toplam(xs)\n let i = 0\n let t = 0\n while i < uzunluk(xs)\n"
               "  t = t + xs[i]\n  i = i + 1\n end\n return t\nend\n"
               "print(toplam([1, 2, 3, 4]))\n")
        self.assertEqual(vm_out(src), ["10"])
        self.assertEqual(interp_out(src), ["10"])

    def test_return_type_inferred_from_text(self):
        src = 'fn selam(ad)\n return "Merhaba " + ad\nend\nprint(selam("Ada"))\n'
        self.assertEqual(vm_out(src), ["Merhaba Ada"])

    def test_bare_list_declaration_accepts_any_list(self):
        src = "let numbers: list = [10, 20, 30]\nprint(len(numbers))\n"
        self.assertEqual(vm_out(src), ["3"])

    def test_bare_list_declaration_rejects_non_list(self):
        with self.assertRaisesRegex(LowerError, "liste bekleniyor"):
            lower_source('let numbers: list = 5\n')

    def test_conflicting_call_types_are_an_error(self):
        src = "fn f(x)\n return x\nend\nprint(f(1))\nprint(f(\"a\"))\n"
        with self.assertRaisesRegex(LowerError, "farklı türlerle"):
            lower_source(src)

    def test_uncalled_function_gets_no_type(self):
        with self.assertRaisesRegex(LowerError, "tür gerekli"):
            lower_source("fn f(x)\n print(x)\nend\n")

    def test_inference_does_not_change_declared_types(self):
        src = "fn f(x: int)\n return x\nend\nprint(f(3))\n"
        self.assertEqual(vm_out(src), ["3"])
        with self.assertRaises(LowerError):
            lower_source("fn f(x: int)\n return x\nend\nprint(f(\"a\"))\n")

    def test_mutual_recursion_through_inferred_types(self):
        src = ("fn ciftmi(n)\n if n == 0\n  return true\n end\n return tekmi(n - 1)\nend\n"
               "fn tekmi(n)\n if n == 0\n  return false\n end\n return ciftmi(n - 1)\nend\n"
               "print(ciftmi(10))\nprint(tekmi(7))\n")
        self.assertEqual(vm_out(src), ["True", "True"])
        self.assertEqual(interp_out(src), ["True", "True"])


if __name__ == "__main__":
    unittest.main()
