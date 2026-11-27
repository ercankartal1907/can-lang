import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.ir import IREvaluator
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def three(src):
    module = lower_statements(load_program(src))
    evaluator = IREvaluator(module, granted={"console.write"})
    evaluator.call(TOPLEVEL, [])
    vm = VM(compile_module(module), granted={"console.write"})
    vm.call(TOPLEVEL, [])
    bc = []
    VM(decode(encode(compile_module(module))), granted={"console.write"}, output=bc.append).call(TOPLEVEL, [])
    return evaluator.printed, vm.printed, bc


DOUBLE = "let iki_kat = fn(x: tam): tam\n return x * 2\nend\nyazdır(iki_kat(21))\n"
AS_ARGUMENT = ("fn uygula(f: işlev(tam): tam, x: tam): tam\n return f(x)\nend\n"
               "yazdır(uygula(fn(x: tam): tam\n return x + 1\nend, 4))\n")
CAPTURE = ("fn f(): tam\n let k = 10\n let h = fn(x: tam): tam\n  return x + k\n end\n return h(1)\nend\n"
           "yazdır(f())\n")
COPY = "let k = 1\nlet h = fn(): tam\n return k\nend\nk = 2\nyazdır(h())\n"


class AnonymousFunctionTests(unittest.TestCase):
    def test_bound_to_a_name_and_called_on_every_engine(self):
        self.assertEqual(interp(DOUBLE), ["42"])
        self.assertEqual(three(DOUBLE), (["42"], ["42"], ["42"]))

    def test_passed_as_an_argument(self):
        self.assertEqual(interp(AS_ARGUMENT), ["5"])
        self.assertEqual(three(AS_ARGUMENT), (["5"], ["5"], ["5"]))

    def test_captures_visible_values(self):
        self.assertEqual(interp(CAPTURE), ["11"])
        self.assertEqual(three(CAPTURE), (["11"], ["11"], ["11"]))

    def test_captured_value_is_a_copy_taken_when_written(self):
        self.assertEqual(interp(COPY), ["1"])
        self.assertEqual(three(COPY), (["1"], ["1"], ["1"]))

    def test_writing_a_captured_variable_is_refused(self):
        src = "let n = 0\nlet f = fn(): tam\n n = n + 1\n return n\nend\nyazdır(f())\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_untyped_anonymous_function_is_not_a_value(self):
        src = "let f = fn(x)\n return x\nend\nyazdır(f(1))\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_auto_runs_it_on_the_vm(self):
        out = []
        ran = run_program(DOUBLE, frozenset({"console.write"}), ".can_sandbox_unused", out.append, engine="auto")
        self.assertEqual((ran, out), ("vm", ["42"]))


    def test_called_in_place(self):
        src = "yazdır((fn(x: tam): tam\n return x * 3\nend)(7))\n"
        self.assertEqual(interp(src), ["21"])
        self.assertEqual(three(src), (["21"], ["21"], ["21"]))

    def test_in_place_call_checks_argument_types(self):
        src = "yazdır((fn(x: tam): tam\n return x\nend)(\"a\"))\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

if __name__ == "__main__":
    unittest.main()
