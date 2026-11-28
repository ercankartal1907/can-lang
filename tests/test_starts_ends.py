import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter

PROGRAM = (
    'if başlar("kalem", "ka")\n    yazdır("baş")\nelse\n    yazdır("yok")\nend\n'
    'if biter("kalem", "lem")\n    yazdır("son")\nelse\n    yazdır("yok")\nend\n'
    'if biter("kalem", "ka")\n    yazdır("yanlış")\nelse\n    yazdır("doğru")\nend\n'
)
EXPECTED = ["baş", "son", "doğru"]
GRANTS = frozenset({"console.write"})


class StartsEndsTests(unittest.TestCase):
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
            Interpreter(output=[].append).run('yazdır(başlar(5, "a"))\n')
        with self.assertRaises(LowerError):
            lower_statements(load_program('if biter("a", 5)\n    yazdır("x")\nend\n'))


if __name__ == "__main__":
    unittest.main()
