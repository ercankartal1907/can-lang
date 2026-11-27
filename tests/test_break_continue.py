import unittest

from can.engine import run_program
from can.errors import CANError
from can.lower import LowerError, lower_statements
from can.engine import load_program
from can.runtime import Interpreter


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


class BreakContinueTests(unittest.TestCase):
    def test_break_leaves_the_loop(self):
        src = "let i = 0\nwhile doğru\n if i == 3\n  kır\n end\n yazdır(i)\n i = i + 1\nend\n"
        self.assertEqual(interp(src), ["0", "1", "2"])

    def test_continue_skips_the_rest_of_the_turn(self):
        src = "let i = 0\nwhile i < 6\n i = i + 1\n if i % 2 == 0\n  devam\n end\n yazdır(i)\nend\n"
        self.assertEqual(interp(src), ["1", "3", "5"])

    def test_continue_in_a_for_each_loop_does_not_loop_forever(self):
        src = "for x içinde [1, 2, 3, 4]\n if x % 2 == 0\n  devam\n end\n yazdır(x)\nend\n"
        self.assertEqual(interp(src), ["1", "3"])

    def test_break_affects_only_the_innermost_loop(self):
        src = ("for a içinde [1, 2]\n for b içinde [10, 20, 30]\n  if b == 20\n   kır\n  end\n"
               "  yazdır(a + b)\n end\nend\n")
        self.assertEqual(interp(src), ["11", "12"])

    def test_outside_a_loop_is_a_syntax_error(self):
        with self.assertRaisesRegex(CANError, "yalnızca bir döngü"):
            interp("kır\n")

    def test_inside_a_function_in_a_loop_is_still_an_error(self):
        src = "while doğru\n fn f()\n  kır\n end\nend\n"
        with self.assertRaisesRegex(CANError, "yalnızca bir döngü"):
            interp(src)

    def test_break_lowers_and_agrees_on_every_engine(self):
        src = "let i = 0\nwhile i < 9\n i = i + 1\n if i == 2\n  kır\n end\nend\nyazdır(i)\n"
        lower_statements(load_program(src))  # no longer refused
        out = []
        ran = run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", out.append, engine="auto")
        self.assertEqual(ran, "vm")
        self.assertEqual(out, ["2"])
        vm_out = []
        run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
        self.assertEqual(vm_out, ["2"])

    def test_variables_after_a_loop_with_break_and_continue(self):
        src = ("let toplam = 0\nlet i = 0\nwhile doğru\n i = i + 1\n if i % 2 == 0\n  devam\n end\n"
               " if i > 7\n  kır\n end\n toplam = toplam + i\nend\nyazdır(toplam)\nyazdır(i)\n")
        # i: 1 2 3 .. 7 added, 8 skipped by devam, 9 breaks the loop
        self.assertEqual(interp(src), ["16", "9"])
        vm_out = []
        run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
        self.assertEqual(vm_out, ["16", "9"])

    def test_for_each_with_continue_and_break_on_the_vm(self):
        src = ("for x içinde [1, 2, 3, 4, 5, 6]\n if x == 5\n  kır\n end\n"
               " if x % 2 == 0\n  devam\n end\n yazdır(x)\nend\n")
        self.assertEqual(interp(src), ["1", "3"])
        vm_out = []
        run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
        self.assertEqual(vm_out, ["1", "3"])

    def test_nested_break_only_leaves_the_inner_loop_on_the_vm(self):
        src = ("let n = 0\nwhile n < 2\n n = n + 1\n let m = 0\n while doğru\n  m = m + 1\n"
               "  if m == 2\n   kır\n  end\n end\n yazdır(m + n * 10)\nend\n")
        self.assertEqual(interp(src), ["12", "22"])
        vm_out = []
        run_program(src, frozenset({"console.write"}), ".can_sandbox_unused", vm_out.append, engine="vm")
        self.assertEqual(vm_out, ["12", "22"])

    def test_forced_vm_runs_break_programs(self):
        out = []
        ran = run_program("while doğru\n kır\nend\nyazdır(1)\n", frozenset({"console.write"}),
                          ".can_sandbox_unused", out.append, engine="vm")
        self.assertEqual((ran, out), ("vm", ["1"]))


if __name__ == "__main__":
    unittest.main()
