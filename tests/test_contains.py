import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter

PROGRAM = (
    'if içerir("kalem", "ale")\n    yazdır("var")\nelse\n    yazdır("yok")\nend\n'
    'if içerir("kalem", "xyz")\n    yazdır("var")\nelse\n    yazdır("yok")\nend\n'
)
EXPECTED = ["var", "yok"]
GRANTS = frozenset({"console.write"})


class ContainsTests(unittest.TestCase):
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

    def test_case_sensitive_and_empty_part(self):
        out = []
        Interpreter(output=out.append).run(
            'if içerir("kalem", "Ale")\n    yazdır("var")\nelse\n    yazdır("yok")\nend\n'
            'if içerir("kalem", "")\n    yazdır("var")\nelse\n    yazdır("yok")\nend\n')
        self.assertEqual(out, ["yok", "var"])

    def test_only_text_is_accepted(self):
        with self.assertRaises(CANError):
            Interpreter(output=[].append).run('yazdır(içerir(5, "a"))\n')
        with self.assertRaises(LowerError):
            lower_statements(load_program('if içerir("a", 5)\n    yazdır("x")\nend\n'))


if __name__ == "__main__":
    unittest.main()
