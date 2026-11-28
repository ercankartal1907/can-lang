import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter

PROGRAM = 'yazdır("[" + kırp("  kalem \\n") + "]")\nyazdır("[" + trim("\\tayşe ") + "]")\n'
EXPECTED = ["[kalem]", "[ayşe]"]
GRANTS = frozenset({"console.write"})


class TrimTests(unittest.TestCase):
    def test_all_engines_agree(self):
        out = []
        Interpreter(output=out.append).run(PROGRAM)
        self.assertEqual(out, EXPECTED)
        module = lower_statements(load_program(PROGRAM))
        ev = IREvaluator(module, granted=GRANTS)
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, EXPECTED)
        vm = VM(compile_module(module), granted=GRANTS)
        vm.call(TOPLEVEL, [])
        self.assertEqual(vm.printed, EXPECTED)
        bc = []
        VM(decode(encode(compile_module(module))), granted=GRANTS, output=bc.append).call(TOPLEVEL, [])
        self.assertEqual(bc, EXPECTED)

    def test_only_text_is_accepted(self):
        with self.assertRaises(CANError):
            Interpreter(output=[].append).run('yazdır(kırp(5))\n')
        with self.assertRaises(LowerError):
            lower_statements(load_program('yazdır(kırp(5))\n'))


if __name__ == "__main__":
    unittest.main()
