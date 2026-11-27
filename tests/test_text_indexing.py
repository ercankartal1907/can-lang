import unittest

from can.engine import run_program
from can.errors import CANError
from can.ir import IRRuntimeError
from can.engine import load_program
from can.lower import LowerError, lower_statements
from can.runtime import Interpreter
from can.bytecode import VM, compile_module
from can.lower import TOPLEVEL


def both(src):
    out = []
    Interpreter(output=out.append).run(src)
    vm_out = []
    run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
    return out, vm_out


class TextIndexingTests(unittest.TestCase):
    def test_index_and_for_each_over_text_agree(self):
        src = 'let kelime = "çiçek ve çay"\nyazdır(kelime[0])\nyazdır(kelime[2])\n' \
              'let sayi = 0\nfor c içinde kelime\n if c == "ç"\n  sayi = sayi + 1\n end\nend\nyazdır(sayi)\n'
        interp_out, vm_out = both(src)
        self.assertEqual(interp_out, ["ç", "ç", "3"])
        self.assertEqual(vm_out, interp_out)

    def test_out_of_bounds_and_negative_are_errors_everywhere(self):
        src = 'fn harf(s: metin, i: tam): metin\n return s[i]\nend\nyazdır(harf("ab", 5))\n'
        with self.assertRaises(CANError):
            Interpreter(output=[].append).run(src)
        with self.assertRaises(IRRuntimeError):
            run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", [].append, engine="vm")
        with self.assertRaises(CANError):
            Interpreter(output=[].append).run('let s = "ab"\nyazdır(s[-1])\n')

    def test_text_element_is_text_for_the_checker(self):
        with self.assertRaises(LowerError):
            lower_statements(load_program('fn f(): tam\n return "abc"[0]\nend\n'))

    def test_index_must_be_an_integer(self):
        with self.assertRaises(LowerError):
            lower_statements(load_program('fn f(): metin\n return "abc"[1.0]\nend\n'))

    def test_text_is_not_assignable_by_index(self):
        with self.assertRaises(LowerError):
            lower_statements(load_program('let s = "ab"\ns[0] = "x"\n'))


if __name__ == "__main__":
    unittest.main()
