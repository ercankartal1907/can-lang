import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import TOPLEVEL, lower_statements
from can.runtime import Interpreter
from can.lower import LowerError

PROGRAM = 'let kelime = "kayak"\nyazdır(büyük_harf(kelime))\nyazdır(küçük_harf("MERHABA"))\n' \
          'yazdır(upper("abc") + lower("XYZ"))\n'
EXPECTED = ["KAYAK", "merhaba", "ABCxyz"]


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


class TextCaseTests(unittest.TestCase):
    def test_all_engines_agree(self):
        self.assertEqual(interp(PROGRAM), EXPECTED)
        module = lower_statements(load_program(PROGRAM))
        ev = IREvaluator(module, granted=frozenset({"console.write"}))
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, EXPECTED)
        vm = VM(compile_module(module), granted=frozenset({"console.write"}))
        vm.call(TOPLEVEL, [])
        self.assertEqual(vm.printed, EXPECTED)
        bc = []
        VM(decode(encode(compile_module(module))), granted=frozenset({"console.write"}),
           output=bc.append).call(TOPLEVEL, [])
        self.assertEqual(bc, EXPECTED)

    def test_only_text_is_accepted(self):
        with self.assertRaises(CANError):
            interp('yazdır(büyük_harf(5))\n')
        with self.assertRaises(LowerError):
            lower_statements(load_program('yazdır(küçük_harf(5))\n'))

    def test_turkish_rules_apply(self):
        # decision 0015: i -> İ, ı -> I, I -> ı, İ -> i
        self.assertEqual(interp('yazdır(büyük_harf("i"))\n'), ["İ"])
        self.assertEqual(interp('yazdır(büyük_harf("ıslak"))\n'), ["ISLAK"])
        self.assertEqual(interp('yazdır(küçük_harf("I"))\n'), ["ı"])
        self.assertEqual(interp('yazdır(küçük_harf("İSTANBUL"))\n'), ["istanbul"])
        module = lower_statements(load_program('yazdır(büyük_harf("i"))\nyazdır(küçük_harf("I"))\n'))
        ev = IREvaluator(module, granted=frozenset({"console.write"}))
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, ["İ", "ı"])


if __name__ == "__main__":
    unittest.main()
