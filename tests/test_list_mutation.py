import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, dumps, loads
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

FILL = """
fn doldur(xs: liste[tam], n: int): liste[tam]
    let i: int = 0
    while i < n
        xs[i] = i * i
        i = i + 1
    end
    return xs
end
fn ayni_degil(): tam
    let a = [1, 2]
    let b = a
    b[0] = 9
    yazdır(a)
    yazdır(b)
    return a[0] + b[0]
end
"""


def interp_out(src, call):
    out = []
    Interpreter(output=out.append).run(src + "\n" + call)
    return out


class ListMutationTests(unittest.TestCase):
    def test_loop_fills_list_through_phi(self):
        module = lower_source(FILL)
        value = IREvaluator(module).call("doldur", [[0, 0, 0, 0], 4])
        vm_value = VM(compile_module(module)).call("doldur", [[0, 0, 0, 0], 4])
        self.assertEqual(value, [0, 1, 4, 9])
        self.assertEqual(vm_value, value)
        self.assertEqual(interp_out(FILL, "print(doldur([0, 0, 0, 0], 4))"), ["[0, 1, 4, 9]"])

    def test_value_semantics_no_aliasing(self):
        expected = interp_out(FILL, "ayni_degil()")
        self.assertEqual(expected, ["[1, 2]", "[9, 2]"])
        module = lower_source(FILL)
        evaluator = IREvaluator(module, granted={"console.write"})
        self.assertEqual(evaluator.call("ayni_degil", []), 10)
        self.assertEqual(evaluator.printed, expected)
        vm = VM(compile_module(module), granted={"console.write"})
        self.assertEqual(vm.call("ayni_degil", []), 10)
        self.assertEqual(vm.printed, expected)

    def test_bounds_checked_in_every_engine(self):
        src = "fn f(i: int): tam\n let xs = [1, 2]\n xs[i] = 5\n return xs[0]\nend\n"
        with self.assertRaisesRegex(IRRuntimeError, "sınır dışı"):
            IREvaluator(lower_source(src)).call("f", [2])
        with self.assertRaisesRegex(IRRuntimeError, "sınır dışı"):
            VM(compile_module(lower_source(src))).call("f", [2])
        with self.assertRaises(CANError):
            Interpreter().run("let xs = [1, 2]\nxs[2] = 5")
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_source(src)).call("f", [-1])

    def test_element_type_checked(self):
        with self.assertRaisesRegex(LowerError, "elemanı türüyle"):
            lower_source('fn f(): tam\n let xs = [1, 2]\n xs[0] = "a"\n return 0\nend\n')
        # the interpreter checks element types only when the variable is declared
        with self.assertRaises(CANError):
            Interpreter().run('let xs: liste[tam] = [1, 2]\nxs[0] = "a"')

    def test_index_assignment_only_on_lists(self):
        with self.assertRaisesRegex(LowerError, "yalnızca liste"):
            lower_source("fn f(x: tam): tam\n x[0] = 1\n return x\nend\n")

    def test_serialization_keeps_list_set(self):
        module = loads(dumps(lower_source(FILL)))
        self.assertEqual(IREvaluator(module).call("doldur", [[0, 0, 0], 3]), [0, 1, 4])


if __name__ == "__main__":
    unittest.main()
