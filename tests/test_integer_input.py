import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import TOPLEVEL, lower_statements
from can.runtime import Interpreter
from can.security import SecurityPolicy

from test_console_input import feeder

PROGRAM = "let sayi = tam_oku()\nyazdır(sayi * 2)\n"
GRANTS = frozenset({"console.write", "console.read"})


def interp(lines, grants=GRANTS, src=PROGRAM):
    out = []
    Interpreter(output=out.append, policy=SecurityPolicy(granted_capabilities=grants),
                reader=feeder(lines)).run(src)
    return out


class IntegerInputTests(unittest.TestCase):
    def test_every_engine_reads_the_number(self):
        self.assertEqual(interp(["21"]), ["42"])
        module = lower_statements(load_program(PROGRAM))
        ev = IREvaluator(module, granted=GRANTS, reader=feeder(["21"]))
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, ["42"])
        vm = VM(compile_module(module), granted=GRANTS, reader=feeder(["21"]))
        vm.call(TOPLEVEL, [])
        self.assertEqual(vm.printed, ["42"])
        bc = []
        VM(decode(encode(compile_module(module))), granted=GRANTS, output=bc.append,
           reader=feeder(["21"])).call(TOPLEVEL, [])
        self.assertEqual(bc, ["42"])

    def test_text_that_is_not_a_number_stops_with_the_text(self):
        with self.assertRaisesRegex(CANError, "'abc' bir tam sayı değil"):
            interp(["abc"])
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_statements(load_program(PROGRAM)), granted=GRANTS,
                        reader=feeder(["abc"])).call(TOPLEVEL, [])

    def test_denied_without_the_grant(self):
        with self.assertRaisesRegex(CANError, "İzin reddedildi"):
            interp(["21"], grants=frozenset({"console.write"}))

    def test_the_alias_works(self):
        self.assertEqual(interp(["5"], src="yazdır(read_int() + 1)\n"), ["6"])


if __name__ == "__main__":
    unittest.main()
