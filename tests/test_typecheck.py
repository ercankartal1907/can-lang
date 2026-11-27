import re
import unittest

from can.engine import run_program
from can.errors import CANError
from can.lower import LowerError, lower_source


def checker_error(src):
    try:
        lower_source(src)
    except LowerError as ex:
        return str(ex)
    raise AssertionError("expected a type error")


class TypeCheckerTests(unittest.TestCase):
    def assertTypeError(self, src, line, pattern):
        msg = checker_error(src)
        self.assertTrue(msg.startswith("tür uyuşmazlığı") or re.match(rf"^{line}\. satır", msg), msg)
        self.assertRegex(msg, rf"^{line}\. satır, \d+\. sütun: tür uyuşmazlığı: .*{pattern}")

    def test_mixed_operands_report_line_and_column(self):
        src = "let a = 1\nlet b = a + \"x\"\n"
        self.assertTypeError(src, 2, "türler uyuşmuyor")

    def test_non_bool_condition(self):
        src = "let a = 1\nif a\n yazdır(a)\nson\n"
        self.assertTypeError(src, 2, "koşul bool olmalı")

    def test_call_arity(self):
        src = "fn f(x: tam): tam\n return x\nend\nyazdır(f(1, 2))\n"
        self.assertTypeError(src, 4, "1 argüman bekleniyor")

    def test_return_type_mismatch(self):
        src = 'fn f(): tam\n return "a"\nend\n'
        self.assertTypeError(src, 2, "dönüş değeri")

    def test_mixed_list_elements(self):
        src = 'let xs = [1, "a"]\n'
        self.assertTypeError(src, 1, "liste elemanlarının")

    def test_declared_let_type_mismatch(self):
        src = 'let x: tam = "a"\n'
        self.assertTypeError(src, 1, "bekleniyor")

    def test_unknown_types_are_left_to_lowering(self):
        # x has no inferable type (never called), so the checker stays silent
        msg = checker_error("fn f(x)\n return x + 1\nend\n")
        self.assertNotIn("tür uyuşmazlığı", msg)
        self.assertIn("tür gerekli", msg)

    def test_checker_error_falls_back_to_interpreter_with_position(self):
        # the checker rejects it, so auto falls back; the interpreter reports the same line
        with self.assertRaisesRegex(CANError, r"^2\. satır"):
            run_program("let a = 1\nlet b = a + \"x\"\n", frozenset(), ".can_sandbox_unused", [].append)


if __name__ == "__main__":
    unittest.main()
