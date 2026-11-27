import unittest

from can.bytecode import VM, compile_module, disassemble
from can.ir import IREvaluator, IRRuntimeError
from can.lower import lower_source
from can.runtime import Interpreter

from test_lower import PROGRAMS, interp

SWAP_PHI = """
fn fibit(n: int): int
    let b: int = 1
    let a: int = 0
    let i: int = 0
    while i < n
        let t: int = a + b
        a = b
        b = t
        i = i + 1
    end
    return a
end
"""


class BytecodeEquivalenceTests(unittest.TestCase):
    """VM result must equal IR evaluator result and interpreter result."""

    def test_programs_match_ir_and_interpreter(self):
        for label, (src, name, cases) in PROGRAMS.items():
            module = lower_source(src)
            vm = VM(compile_module(module))
            evaluator = IREvaluator(module)
            for args in cases:
                with self.subTest(program=label, args=args):
                    vm_value = str(vm.call(name, args))
                    self.assertEqual(vm_value, str(evaluator.call(name, args)))
                    self.assertEqual(vm_value, interp(src, name, args))

    def test_parallel_phi_swap(self):
        # b is declared first, so the header phi for b is stored before a's phi reads it.
        # A naive in-order move would then copy the new b into a. The staged move must not.
        vm = VM(compile_module(lower_source(SWAP_PHI)))
        self.assertEqual(vm.call("fibit", [15]), 610)
        out = []
        Interpreter(output=out.append).run(SWAP_PHI + "\nprint(fibit(15))")
        self.assertEqual(out, ["610"])

    def test_recursion(self):
        src = PROGRAMS["fib"][0]
        self.assertEqual(VM(compile_module(lower_source(src))).call("fib", [20]), 6765)

    def test_overflow_traps(self):
        src = "fn sq(x: int): int\n return x * x\nend\n"
        vm = VM(compile_module(lower_source(src)))
        with self.assertRaisesRegex(IRRuntimeError, "taşma"):
            vm.call("sq", [2 ** 40])

    def test_division_by_zero_traps(self):
        src = "fn d(a: float, b: float): float\n return a / b\nend\n"
        vm = VM(compile_module(lower_source(src)))
        with self.assertRaisesRegex(IRRuntimeError, "Sıfıra"):
            vm.call("d", [1.0, 0.0])

    def test_argument_types_checked(self):
        src = "fn id(x: int): int\n return x\nend\n"
        vm = VM(compile_module(lower_source(src)))
        with self.assertRaises(IRRuntimeError):
            vm.call("id", [True])

    def test_step_budget(self):
        import can.ir.eval as ev
        src = "fn loop(n: int): int\n let i: int = 0\n while i < n\n i = i + 1\n end\n return i\nend\n"
        old = ev.MAX_STEPS
        ev.MAX_STEPS = 500
        try:
            with self.assertRaisesRegex(IRRuntimeError, "bütçe"):
                VM(compile_module(lower_source(src))).call("loop", [10 ** 6])
        finally:
            ev.MAX_STEPS = old

    def test_disassembly_lists_every_function(self):
        text = disassemble(compile_module(lower_source(PROGRAMS["topla"][0])))
        self.assertIn("fn topla(n)", text)
        self.assertIn("RET", text)
        self.assertIn("JMPIF", text)


if __name__ == "__main__":
    unittest.main()
