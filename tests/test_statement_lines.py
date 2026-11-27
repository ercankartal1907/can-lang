import unittest

from can.engine import load_program
from can.errors import CANError
from can.runtime import Interpreter

KARE = "fn kare(x: tam): tam\n return x * x\nend\n"
VER = "fn ver(): işlev(tam): tam\n return kare\nend\n"


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


class StatementLineTests(unittest.TestCase):
    def test_same_line_call_on_a_call_result_still_works(self):
        self.assertEqual(interp(KARE + VER + "yazdır(ver()(3))\n"), ["9"])

    def test_a_paren_on_a_new_line_is_a_syntax_error(self):
        # no statement starts with `(`, so a new-line `(` cannot be a call on ver()'s result
        with self.assertRaisesRegex(CANError, "bir deyim '\\(' ile başlayamaz"):
            interp(KARE + VER + "let f = ver()\n(3)\nyazdır(f(4))\n")

    def test_arguments_spread_over_lines_are_unchanged(self):
        src = KARE + "yazdır(kare(\n 5))\n"
        self.assertEqual(interp(src), ["25"])

if __name__ == "__main__":
    unittest.main()
