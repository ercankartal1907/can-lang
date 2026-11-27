import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter

KARE = "fn kare(x: tam): tam\n return x * x\nend\n"
VER = "fn ver(): işlev(tam): tam\n return kare\nend\n"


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


class CallOnResultTests(unittest.TestCase):
    def test_call_on_the_result_of_a_call(self):
        src = KARE + VER + "yazdır(ver()(3))\n"
        self.assertEqual(interp(src), ["9"])
        self.assertEqual(three(src), (["9"], ["9"], ["9"]))

    def test_argument_types_are_checked(self):
        src = KARE + VER + 'yazdır(ver()("a"))\n'
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_calling_a_result_that_is_not_a_function_is_refused(self):
        src = "fn sayi(): tam\n return 4\nend\nyazdır(sayi()(1))\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_a_function_that_returns_a_function_that_returns_a_function(self):
        src = ("fn uc(): işlev(): işlev(tam): tam\n return fn(): işlev(tam): tam\n  return kare\n end\nend\n"
               + KARE + "yazdır(uc()()(5))\n")
        self.assertEqual(interp(src), ["25"])
        self.assertEqual(three(src)[1], ["25"])


if __name__ == "__main__":
    unittest.main()
