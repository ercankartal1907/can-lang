import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, dumps, loads
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

from test_lower import interp

LISTS = """
fn toplam(xs: liste[tam]): tam
    let i: int = 0
    let t: int = 0
    while i < uzunluk(xs)
        t = t + xs[i]
        i = i + 1
    end
    return t
end
fn ikiye(xs: liste[tam]): liste[tam]
    return [xs[0] * 2, xs[1] * 2]
end
fn ana(n: int): tam
    let a = [1, 2, 3]
    let b = ikiye(a)
    return toplam(b) + n
end
fn birlestir(parcalar: liste[metin]): metin
    let s: metin = ""
    let i: int = 0
    while i < len(parcalar)
        s = s + parcalar[i]
        i = i + 1
    end
    return s
end
fn ilk_ad(ad: metin): liste[metin]
    return [ad, ad + "!"]
end
"""


def run_three(src, name, args):
    module = lower_source(src)
    ir_value = IREvaluator(module).call(name, args)
    vm_value = VM(compile_module(module)).call(name, args)
    return ir_value, vm_value


class ListParameterTests(unittest.TestCase):
    def test_list_crosses_function_boundaries(self):
        ir_value, vm_value = run_three(LISTS, "ana", [10])
        self.assertEqual(ir_value, 16)  # ikiye([1,2,3]) = [2,4] -> sum 6, + 10
        self.assertEqual(vm_value, 16)
        self.assertEqual(interp(LISTS, "ana", [10]), "16")

    def test_text_list_parameter_and_return(self):
        ir_value, vm_value = run_three(LISTS, "birlestir", [["a", "b", "c"]])
        self.assertEqual(ir_value, "abc")
        self.assertEqual(vm_value, "abc")
        self.assertEqual(interp(LISTS, "birlestir", [["a", "b", "c"]]), "abc")

    def test_list_returned_from_function(self):
        ir_value, _ = run_three(LISTS, "ilk_ad", ["Ada"])
        self.assertEqual(ir_value, ["Ada", "Ada!"])
        out = []
        Interpreter(output=out.append).run(LISTS + '\nprint(ilk_ad("Ada"))')
        self.assertEqual(out, [str(ir_value)])

    def test_serialized_module_keeps_list_signatures(self):
        module = loads(dumps(lower_source(LISTS)))
        self.assertEqual(IREvaluator(module).call("toplam", [[1, 2, 3]]), 6)

    def test_ir_rejects_wrong_element_type_at_call(self):
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_source(LISTS)).call("toplam", [["x"]])
        with self.assertRaises(IRRuntimeError):
            VM(compile_module(lower_source(LISTS))).call("toplam", [["x"]])

    def test_interpreter_checks_list_parameter_element_type(self):
        with self.assertRaises(CANError):
            Interpreter().run(LISTS + '\nprint(toplam(["x"]))')

    def test_declared_list_variable_checked(self):
        with self.assertRaises(CANError):
            Interpreter().run('let xs: liste[tam] = ["a"]')
        out = []
        Interpreter(output=out.append).run('let xs: liste[tam] = [1, 2]\nprint(xs)')
        self.assertEqual(out, ["[1, 2]"])


class ListParameterRejectTests(unittest.TestCase):
    def test_bare_liste_needs_a_call_site_to_infer_from(self):
        with self.assertRaisesRegex(LowerError, "tür gerekli"):
            lower_source("fn f(xs: liste): tam\n return 1\nend\n")

    def test_nested_list_parameter_is_accepted_but_a_bare_inner_list_is_not(self):
        lower_source("fn f(xs: liste[liste[tam]]): tam\n return 1\nend\n")
        with self.assertRaises(CANError):
            lower_source("fn f(xs: liste[liste]): tam\n return 1\nend\n")

    def test_wrong_argument_type_rejected(self):
        src = LISTS + '\nfn bad(): tam\n return toplam(["a"])\nend\n'
        with self.assertRaisesRegex(LowerError, "argüman türü"):
            lower_source(src)

    def test_return_type_mismatch_rejected(self):
        src = "fn f(xs: liste[tam]): liste[metin]\n return xs\nend\n"
        with self.assertRaises(LowerError):
            lower_source(src)


if __name__ == "__main__":
    unittest.main()
