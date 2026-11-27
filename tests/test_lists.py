import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, IRValidationError, dumps, loads, validate_module
from can.ir.core import CANType, Literal, TypeKind, VarRef
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

from test_lower import interp

SUM = """
fn toplam_liste(n: int): int
    let xs = [1, 2, 3, 4]
    let i: int = 0
    let total: int = 0
    while i < uzunluk(xs)
        total = total + xs[i] * n
        i = i + 1
    end
    return total
end
"""

PRINTS = """
fn goster()
    let xs = [1, 2]
    yazdır(xs)
    let ad = ["a", "b"]
    yazdır(ad)
    yazdır(len("merhaba"))
end
fn kare_sum(n: int): int
    let xs = [n, n * 2, n * 3]
    let t: int = 0
    let k: int = 0
    while k < len(xs)
        t = t + xs[k] * xs[k]
        k = k + 1
    end
    return t
end
"""


def both(src, name, args):
    module = lower_source(src)
    evaluator = IREvaluator(module, granted={"console.write"})
    value = evaluator.call(name, args)
    vm = VM(compile_module(module), granted={"console.write"})
    return value, evaluator.printed, vm.call(name, args), vm.printed


def interp_output(src, call):
    out = []
    Interpreter(output=out.append).run(src + "\n" + call)
    return out


class ListTests(unittest.TestCase):
    def test_sum_matches_interpreter(self):
        value, _, vm_value, _ = both(SUM, "toplam_liste", [3])
        self.assertEqual(value, 30)
        self.assertEqual(vm_value, 30)
        self.assertEqual(interp(SUM, "toplam_liste", [3]), "30")

    def test_print_and_len_match_interpreter(self):
        expected = interp_output(PRINTS, "goster()")
        _, printed, _, vm_printed = both(PRINTS, "goster", [])
        self.assertEqual(printed, expected)
        self.assertEqual(vm_printed, expected)

    def test_squares_match_interpreter(self):
        # xs = [2, 4, 6] -> 4 + 16 + 36
        value, _, vm_value, _ = both(PRINTS, "kare_sum", [2])
        self.assertEqual(value, 56)
        self.assertEqual(vm_value, 56)
        self.assertEqual(interp(PRINTS, "kare_sum", [2]), "56")

    def test_index_out_of_bounds_traps_in_ir_and_vm(self):
        src = "fn f(i: int): int\n let xs = [1, 2]\n return xs[i]\nend\n"
        with self.assertRaisesRegex(IRRuntimeError, "sınır dışı"):
            IREvaluator(lower_source(src)).call("f", [2])
        with self.assertRaisesRegex(IRRuntimeError, "sınır dışı"):
            VM(compile_module(lower_source(src))).call("f", [2])

    def test_negative_index_rejected_everywhere(self):
        src = "fn f(i: int): int\n let xs = [1, 2]\n return xs[i]\nend\n"
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_source(src)).call("f", [-1])
        with self.assertRaises(IRRuntimeError):
            VM(compile_module(lower_source(src))).call("f", [-1])
        with self.assertRaises(CANError):
            Interpreter().run("let xs = [1, 2]\nprint(xs[-1])")

    def test_text_len_matches_interpreter(self):
        src = 'fn n(s: metin): int\n return len(s)\nend\n'
        self.assertEqual(IREvaluator(lower_source(src)).call("n", ["Çağrı"]), 5)
        self.assertEqual(interp(src, "n", ["Çağrı"]), "5")

    def test_list_roundtrip_through_serialization(self):
        module = loads(dumps(lower_source(SUM)))
        self.assertEqual(IREvaluator(module).call("toplam_liste", [1]), 10)

    def test_list_element_type_survives_serialization(self):
        from can.ir.serial import _type_from, _type_to
        list_type = CANType(TypeKind.ARRAY, element=CANType(TypeKind.STRING))
        self.assertEqual(_type_from(_type_to(list_type), "test"), list_type)
        self.assertNotIn("element", _type_to(CANType(TypeKind.INT, "", 64, True)))


class ListRejectTests(unittest.TestCase):
    def test_list_parameter_rejected(self):
        with self.assertRaises(LowerError):
            lower_source("fn f(xs: liste): int\n return 1\nend\n")

    def test_mixed_element_types_rejected(self):
        with self.assertRaisesRegex(LowerError, "aynı olmalı"):
            lower_source("fn f(): int\n let xs = [1, 2.5]\n return 0\nend\n")

    def test_indexing_a_number_rejected(self):
        with self.assertRaisesRegex(LowerError, "yalnızca liste"):
            lower_source("fn f(x: int): int\n return x[0]\nend\n")

    def test_float_index_rejected(self):
        with self.assertRaisesRegex(LowerError, "tam sayı"):
            lower_source("fn f(): int\n let xs = [1]\n return xs[1.0]\nend\n")

    def test_len_of_number_rejected(self):
        with self.assertRaisesRegex(LowerError, "uzunluk yalnızca"):
            lower_source("fn f(x: int): int\n return uzunluk(x)\nend\n")

    def test_verifier_rejects_non_int_index(self):
        module = lower_source(PRINTS)
        goster = module.functions[1]
        for block in goster.blocks:
            for ins in block.instructions:
                if ins.opcode == "list_make":
                    ins.opcode = "list_get"
                    ins.operands = [VarRef("missing"), Literal(CANType(TypeKind.BOOL), True)]
                    ins.result = "bad"
                    break
        with self.assertRaises(IRValidationError):
            validate_module(module)


if __name__ == "__main__":
    unittest.main()
