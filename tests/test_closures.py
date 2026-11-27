import unittest

from can.engine import load_program, run_program
from can.errors import CANError
from can.lower import LowerError, lower_statements
from can.runtime import Interpreter
from can.ir import IREvaluator


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


CAPTURE = """
fn sayac_olustur(baslangic: tam): tam
    let taban = baslangic * 10
    fn ekle(x: tam): tam
        return taban + x
    end
    return ekle(5)
end
yazdır(sayac_olustur(2))
"""

BY_VALUE = """
fn ustu(): tam
    let k = 1
    fn oku(): tam
        return k
    end
    k = 2
    return oku() * 10 + k
end
yazdır(ustu())
"""


class ClosureTests(unittest.TestCase):
    def test_nested_function_uses_the_captured_value(self):
        self.assertEqual(interp(CAPTURE), ["25"])

    def test_captured_value_is_a_copy_taken_at_creation(self):
        # oku sees k = 1 (taken when oku was written); the outer k is 2 afterwards
        self.assertEqual(interp(BY_VALUE), ["12"])

    def test_nested_name_is_not_visible_outside_its_function(self):
        src = ("fn f(): tam\n let a = 1\n fn g(): tam\n  return a\n end\n return g()\nend\n"
               "yazdır(g())\n")
        with self.assertRaises(CANError):
            interp(src)

    def test_writing_a_captured_variable_is_refused_at_definition(self):
        src = ("fn f(): tam\n let n = 0\n fn artir(): tam\n  n = n + 1\n  return n\n end\n"
               "return artir()\nend\nyazdır(f())\n")
        with self.assertRaisesRegex(CANError, "kapanış dışarıdaki değişkeni değiştiremez"):
            interp(src)

    def test_a_local_of_the_nested_function_may_be_written(self):
        src = ("fn f(): tam\n fn g(): tam\n  let t = 1\n  t = t + 4\n  return t\n end\n return g()\nend\n"
               "yazdır(f())\n")
        self.assertEqual(interp(src), ["5"])

    def test_nested_functions_run_on_the_vm_under_auto(self):
        out = []
        ran = run_program(CAPTURE, frozenset({"console.write"}), ".can_sandbox_unused", out.append, engine="auto")
        self.assertEqual((ran, out), ("vm", ["25"]))
        vm_out = []
        run_program(BY_VALUE, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
        self.assertEqual(vm_out, ["12"])


    def test_all_three_engines_agree(self):
        from can.bytecode import VM, compile_module
        from can.bytecode_format import decode, encode
        from can.lower import TOPLEVEL
        for src, expected in ((CAPTURE, ["25"]), (BY_VALUE, ["12"])):
            with self.subTest(program=expected[0]):
                module = lower_statements(load_program(src))
                evaluator = IREvaluator(module, granted={"console.write"})
                evaluator.call(TOPLEVEL, [])
                ir_out = evaluator.printed
                vm_out = []
                run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
                self.assertEqual(vm_out, expected)
                bc_out = []
                VM(decode(encode(compile_module(module))), granted={"console.write"},
                   output=bc_out.append).call(TOPLEVEL, [])
                self.assertEqual(interp(src), expected)
                self.assertEqual(ir_out, expected)
                self.assertEqual(bc_out, expected)

    def test_a_nested_function_cannot_call_itself(self):
        src = ("fn f(): tam\n let a = 1\n fn g(n: tam): tam\n  return g(n)\n end\n return g(a)\nend\n"
               "yazdır(f())\n")
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

if __name__ == "__main__":
    unittest.main()
