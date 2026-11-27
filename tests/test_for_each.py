import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.engine import load_program
from can.runtime import Interpreter


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def vm(src):
    module = lower_statements(load_program(src))
    machine = VM(compile_module(module), granted={"console.write"})
    machine.call(TOPLEVEL, [])
    return machine.printed


class ForEachTests(unittest.TestCase):
    def test_prints_every_element_on_both_engines(self):
        src = "let xs = [3, 1, 2]\nfor x içinde xs\n yazdır(x * 10)\nend\n"
        self.assertEqual(interp(src), ["30", "10", "20"])
        self.assertEqual(vm(src), ["30", "10", "20"])

    def test_english_keywords(self):
        self.assertEqual(interp("for x in [1, 2]\n yazdır(x)\nend\n"), ["1", "2"])

    def test_nested_loops_use_separate_hidden_names(self):
        src = ("for a içinde [1, 2]\n for b içinde [10, 20]\n  yazdır(a + b)\n end\nend\n")
        self.assertEqual(interp(src), ["11", "21", "12", "22"])
        self.assertEqual(vm(src), ["11", "21", "12", "22"])

    def test_iteration_uses_the_list_bound_at_the_start(self):
        src = "let xs = [1, 2]\nfor x içinde xs\n xs = [9, 9, 9]\n yazdır(x)\nend\n"
        self.assertEqual(interp(src), ["1", "2"])
        self.assertEqual(vm(src), ["1", "2"])

    def test_loop_variable_is_not_visible_after_the_loop(self):
        with self.assertRaises(CANError):
            interp("for x içinde [1]\n yazdır(x)\nend\nyazdır(x)\n")

    def test_shadowing_an_outer_name_is_refused_by_lowering(self):
        with self.assertRaisesRegex(LowerError, "gölgelemek"):
            lower_statements(load_program("let x = 0\nfor x içinde [1]\n yazdır(x)\nend\n"))

    def test_errors_inside_the_body_keep_their_own_line(self):
        src = "let xs = [1]\nfor x içinde xs\n yazdır(x + \"a\")\nend\n"
        with self.assertRaisesRegex(CANError, "^3\\. satır"):
            interp(src)

    def test_missing_in_is_a_syntax_error(self):
        with self.assertRaises(CANError):
            interp("for x xs\n yazdır(x)\nend\n")

    def test_empty_list_prints_nothing(self):
        self.assertEqual(interp("let xs: liste[tam] = []\nfor x içinde xs\n yazdır(x)\nend\n"), [])


if __name__ == "__main__":
    unittest.main()
