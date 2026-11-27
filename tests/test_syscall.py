import unittest

from can.bytecode import VM, compile_module
from can.ir import IREvaluator, IRRuntimeError, IRValidationError, dumps, loads, validate_module
from can.ir.core import CANModule
from can.lower import lower_source
from can.runtime import Interpreter

PRINTING = """
fn say(x: int): int
    yazdır(x)
    return x * 2
end
fn toplam(n: int): int
    let i: int = 0
    let total: int = 0
    while i < n
        total = total + say(i)
        i = i + 1
    end
    return total
end
"""

SHORT = """
fn tell(b: bool): bool
    yazdır(b)
    return b
end
fn ve_kontrol(a: bool, b: bool): bool
    return a and tell(b)
end
fn veya_kontrol(a: bool, b: bool): bool
    return a or tell(b)
end
"""


def interp_run(src, call):
    out = []
    Interpreter(output=out.append).run(src + "\n" + call)
    return out


def ir_run(module, name, args, granted):
    evaluator = IREvaluator(module, granted=granted)
    value = evaluator.call(name, args)
    return value, evaluator.printed


class SyscallTests(unittest.TestCase):
    def test_lowering_declares_console_capability(self):
        self.assertEqual(lower_source(PRINTING).capabilities, frozenset({"console.write"}))

    def test_program_without_print_declares_nothing(self):
        self.assertEqual(lower_source("fn f(x: int): int\n return x\nend\n").capabilities, frozenset())

    def test_print_denied_without_grant(self):
        module = lower_source(PRINTING)
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            IREvaluator(module).call("toplam", [3])
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            VM(compile_module(module)).call("toplam", [3])

    def test_output_matches_interpreter_with_grant(self):
        out = interp_run(PRINTING, "toplam(3)")
        module = lower_source(PRINTING)
        value, printed = ir_run(module, "toplam", [3], {"console.write"})
        self.assertEqual(printed, out)
        self.assertEqual(value, 6)
        vm = VM(compile_module(module), granted={"console.write"})
        self.assertEqual(vm.call("toplam", [3]), 6)
        self.assertEqual(vm.printed, out)

    def test_short_circuit_skips_side_effects_like_interpreter(self):
        module = lower_source(SHORT)
        cases = [("ve_kontrol", [False, True]), ("ve_kontrol", [True, False]),
                 ("ve_kontrol", [True, True]), ("veya_kontrol", [True, False]),
                 ("veya_kontrol", [False, False]), ("veya_kontrol", [False, True])]
        for name, args in cases:
            with self.subTest(fn=name, args=args):
                literal = ", ".join("true" if a else "false" for a in args)
                out = interp_run(SHORT, f"{name}({literal})")
                value, printed = ir_run(module, name, args, {"console.write"})
                self.assertEqual(printed, out)
                vm = VM(compile_module(module), granted={"console.write"})
                self.assertEqual(vm.call(name, args), value)
                self.assertEqual(vm.printed, out)

    def test_verifier_requires_declared_capability(self):
        module = lower_source(PRINTING)
        module.capabilities = frozenset()
        with self.assertRaisesRegex(IRValidationError, "bildirilmemiş"):
            validate_module(module)

    def test_serialized_syscall_roundtrip(self):
        module = loads(dumps(lower_source(PRINTING)))
        value, printed = ir_run(module, "toplam", [2], {"console.write"})
        self.assertEqual(printed, ["0", "1"])
        self.assertEqual(value, 2)

    def test_print_of_bool_and_float(self):
        src = "fn f(a: bool, x: float)\n yazdır(a)\n yazdır(x)\nend\n"
        module = lower_source(src)
        _, printed = ir_run(module, "f", [True, 2.5], {"console.write"})
        self.assertEqual(printed, ["True", "2.5"])


if __name__ == "__main__":
    unittest.main()
