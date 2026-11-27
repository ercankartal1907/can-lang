import re
import unittest

from can.engine import run_program
from can.errors import CANError, located
from can.lower import LowerError, lower_source
from can.runtime import Interpreter


def line_of(message):
    match = re.match(r"^(\d+)\. satır", message)
    return int(match.group(1)) if match else None


def interp_error(src):
    try:
        Interpreter(output=[].append).run(src)
    except CANError as ex:
        return str(ex)
    raise AssertionError("interpreter did not fail")


class LocationTests(unittest.TestCase):
    def test_interpreter_reports_the_failing_line(self):
        src = 'let a = 1\nlet b = 2\nyazdır(zorunlu)\n'
        self.assertEqual(line_of(interp_error(src)), 3, interp_error(src))

    def test_error_inside_a_function_reports_the_inner_line(self):
        src = "fn f(x: tam): tam\n let y: tam = x\n return y + nope\nend\nyazdır(f(1))\n"
        self.assertEqual(line_of(interp_error(src)), 3, interp_error(src))

    def test_nested_block_reports_the_innermost_line(self):
        src = "let i = 0\nwhile i < 2\n if i == 1\n  yazdır(eksik)\n end\n i = i + 1\nend\n"
        self.assertEqual(line_of(interp_error(src)), 4, interp_error(src))

    def test_lowering_reports_the_failing_line(self):
        src = "fn f(x: tam): tam\n let y: tam = x\n return y + nope\nend\n"
        with self.assertRaises(LowerError) as ctx:
            lower_source(src)
        self.assertEqual(line_of(str(ctx.exception)), 3, str(ctx.exception))

    def test_message_is_not_prefixed_twice(self):
        self.assertEqual(located("3. satır: x", 3), "3. satır: x")
        self.assertEqual(located("x", 0), "x")

    def test_fallback_error_is_located(self):
        # the undefined name fails lowering; the interpreter takes over and reports the line
        src = "let a = 1\nfn g(p)\n yazdır(p + eksik)\nend\ng(2)\n"
        with self.assertRaisesRegex(CANError, "^3\\. satır"):
            run_program(src, frozenset(), ".can_sandbox_unused", [].append, engine="auto")

    def test_column_points_at_the_failing_name(self):
        # "yazdır(" is 7 characters, so the name starts at column 8
        self.assertEqual(interp_error("yazdır(zorunlu)\n"),
                         "1. satır, 8. sütun: Tanımsız değişken: zorunlu")

    def test_original_messages_are_kept(self):
        self.assertIn("Tanımsız değişken", interp_error("yazdır(zorunlu)\n"))

    def test_syntax_errors_keep_their_line(self):
        with self.assertRaisesRegex(CANError, "^2\\. satır"):
            Interpreter().run("let a = 1\nlet = 2\n")


if __name__ == "__main__":
    unittest.main()
