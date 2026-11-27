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

PROGRAM = "let fiyat = ondalık_oku()\nyazdır(fiyat * 2.0)\n"
GRANTS = frozenset({"console.write", "console.read"})


def interp(lines, grants=GRANTS, src=PROGRAM):
    out = []
    Interpreter(output=out.append, policy=SecurityPolicy(granted_capabilities=grants),
                reader=feeder(lines)).run(src)
    return out


class DecimalInputTests(unittest.TestCase):
    def test_every_engine_reads_the_decimal(self):
        self.assertEqual(interp(["2.25"]), ["4.5"])
        module = lower_statements(load_program(PROGRAM))
        ev = IREvaluator(module, granted=GRANTS, reader=feeder(["2.25"]))
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, ["4.5"])
        vm = VM(compile_module(module), granted=GRANTS, reader=feeder(["2.25"]))
        vm.call(TOPLEVEL, [])
        self.assertEqual(vm.printed, ["4.5"])
        bc = []
        VM(decode(encode(compile_module(module))), granted=GRANTS, output=bc.append,
           reader=feeder(["2.25"])).call(TOPLEVEL, [])
        self.assertEqual(bc, ["4.5"])

    def test_text_that_is_not_a_decimal_stops_with_the_text(self):
        with self.assertRaisesRegex(CANError, "'abc' bir ondalık sayı değil"):
            interp(["abc"])
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_statements(load_program(PROGRAM)), granted=GRANTS,
                        reader=feeder(["abc"])).call(TOPLEVEL, [])

    def test_non_finite_values_are_refused(self):
        for text in ("inf", "nan", "1e999"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(CANError, "sonlu bir ondalık sayı değil"):
                    interp([text])
                with self.assertRaises(IRRuntimeError):
                    IREvaluator(lower_statements(load_program(PROGRAM)), granted=GRANTS,
                                reader=feeder([text])).call(TOPLEVEL, [])

    def test_denied_without_the_grant(self):
        with self.assertRaisesRegex(CANError, "İzin reddedildi"):
            interp(["2.25"], grants=frozenset({"console.write"}))


if __name__ == "__main__":
    unittest.main()
