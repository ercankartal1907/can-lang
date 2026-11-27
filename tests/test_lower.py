import unittest

from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, dumps, loads, validate_module
from can.ir.core import IRValidationError
from can.lower import LowerError, lower_source
from can.runtime import Interpreter


def fmt(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return '"' + value + '"'
    return repr(value) if isinstance(value, float) else str(value)


def interp(src, name, args):
    out = []
    call = f"{name}({', '.join(fmt(a) for a in args)})"
    Interpreter(output=out.append).run(src + f"\nprint({call})")
    return out[-1]


PROGRAMS = {
    "add": ("""
fn add(a: int, b: int): int
    return a + b
end
""", "add", [[2, 3], [-7, 10]]),
    "maks": ("""
fn maks(a: int, b: int): int
    if a > b
        return a
    else
        return b
    end
end
""", "maks", [[3, 9], [9, 3], [4, 4]]),
    "topla": ("""
fn topla(n: int): int
    let i: int = 0
    let s: int = 0
    while i < n
        s = s + i
        i = i + 1
    end
    return s
end
""", "topla", [[0], [1], [5], [20]]),
    "cift_say": ("""
fn cift_say(n: int): int
    let evens: int = 0
    let i: int = 0
    while i < n
        if i % 2 == 0
            evens = evens + 1
        end
        i = i + 1
    end
    return evens
end
""", "cift_say", [[0], [5], [10]]),
    "fib": ("""
fn fib(n: int): int
    if n < 2
        return n
    end
    return fib(n - 1) + fib(n - 2)
end
""", "fib", [[0], [1], [10], [15]]),
    "alan": ("""
fn alan(r: float): float
    return 3.0 * r * r
end
""", "alan", [[2.0], [0.5]]),
    "xor": ("""
fn xor(a: bool, b: bool): bool
    return (a and not b) or (not a and b)
end
""", "xor", [[True, False], [True, True], [False, False]]),
    "mod_negatif": ("""
fn kalan(x: int): int
    return x % 3
end
""", "kalan", [[-7], [7], [0]]),
    "void_cagri": ("""
fn yardimci(x: int)
    let y: int = x + 1
end
fn ana(x: int): int
    yardimci(x)
    return x * 2
end
""", "ana", [[3]]),
    "ic_ice": ("""
fn sinif(n: int): int
    let toplam: int = 0
    let i: int = 0
    while i < n
        let j: int = 0
        while j < i
            if j == 2
                toplam = toplam + 10
            else
                toplam = toplam + 1
            end
            j = j + 1
        end
        i = i + 1
    end
    return toplam
end
""", "sinif", [[0], [4], [6]]),
}


class EquivalenceTests(unittest.TestCase):
    """IR result must match the tree interpreter for every case."""

    def test_programs_match_interpreter(self):
        for label, (src, name, cases) in PROGRAMS.items():
            module = lower_source(src)
            evaluator = IREvaluator(module)
            for args in cases:
                with self.subTest(program=label, args=args):
                    expected = interp(src, name, args)
                    actual = str(evaluator.call(name, args))
                    self.assertEqual(actual, expected)

    def test_lowered_module_survives_serialization(self):
        src, name, _ = PROGRAMS["topla"]
        restored = loads(dumps(lower_source(src)))
        self.assertEqual(IREvaluator(restored).call(name, [10]), 45)


class LowerRejectTests(unittest.TestCase):
    def assertLowerError(self, src, pattern=None):
        if pattern:
            with self.assertRaisesRegex(LowerError, pattern):
                lower_source(src)
        else:
            with self.assertRaises(LowerError):
                lower_source(src)

    def test_untyped_parameter(self):
        self.assertLowerError("fn f(a)\nend\n", "tür gerekli")

    def test_unsupported_type_list(self):
        from can.errors import CANError
        with self.assertRaises(CANError):  # nested list types are a syntax error
            lower_source("fn f(s: liste[liste[tam]]): int\n return 1\nend\n")

    def test_top_level_return_rejected(self):
        self.assertLowerError("let x = 1\ndöndür x\n", "")

    def test_print_of_empty_list_rejected(self):
        self.assertLowerError("fn f(x: int)\n print([])\nend\n", "boş liste")

    def test_int_division_rejected(self):
        self.assertLowerError("fn f(a: int, b: int): int\n return a / b\nend\n", "'/'")

    def test_type_mismatch_arithmetic(self):
        self.assertLowerError("fn f(a: int, b: float): float\n return a + b\nend\n", "türler uyuşmuyor")

    def test_missing_return_on_some_path(self):
        self.assertLowerError("fn f(a: int): int\n if a > 0\n  return 1\n end\nend\n", "tüm yollar")

    def test_undefined_variable(self):
        self.assertLowerError("fn f(a: int): int\n return b\nend\n", "Tanımsız")

    def test_nested_shadowing_rejected(self):
        src = """
fn f(x: int): int
    if x > 0
        let x: int = 2
    end
    return x
end
"""
        self.assertLowerError(src, "gölgelemek")

    def test_assignment_changes_type(self):
        src = """
fn f(x: int): int
    let y: int = 1
    y = true
    return x
end
"""
        self.assertLowerError(src, "türü")

    def test_non_bool_condition(self):
        self.assertLowerError("fn f(x: int): int\n if x\n  return 1\n end\n return 0\nend\n", "bool")

    def test_call_arity(self):
        src = """
fn g(a: int): int
    return a
end
fn f(x: int): int
    return g(x, x)
end
"""
        self.assertLowerError(src, "argüman bekleniyor")

    def test_void_call_in_expression(self):
        src = """
fn g(a: int)
end
fn f(x: int): int
    return g(x) + 1
end
"""
        self.assertLowerError(src)

    def test_return_type_is_inferred_from_returned_value(self):
        # 0.16.0: an untyped function that returns a value gets that value's type
        lower_source("fn f(x: int)\n return x\nend\n")

    def test_nested_function_lowers_and_is_not_called(self):
        # 0.44.0: a nested function is lifted to the IR; defining it alone is fine
        lower_source("fn f(x: tam): tam\n fn g(y: tam): tam\n  return y\n end\n return x\nend\n")

    def test_unknown_function(self):
        self.assertLowerError("fn f(x: int): int\n return bilinmeyen(x)\nend\n", "Tanımsız fonksiyon")


class EvaluatorTests(unittest.TestCase):
    def test_integer_overflow_traps_in_ir(self):
        src = "fn sq(x: int): int\n return x * x\nend\n"
        evaluator = IREvaluator(lower_source(src))
        with self.assertRaisesRegex(IRRuntimeError, "taşması"):
            evaluator.call("sq", [2 ** 40])

    def test_interpreter_traps_on_overflow_like_ir(self):
        # 0.12.0: `tam` is 64-bit in the interpreter too, so both engines trap.
        src = "fn sq(x: int): int\n return x * x\nend\n"
        with self.assertRaises(CANError):
            interp(src, "sq", [2 ** 40])

    def test_division_by_zero_traps(self):
        src = "fn d(a: float, b: float): float\n return a / b\nend\n"
        with self.assertRaisesRegex(IRRuntimeError, "Sıfıra"):
            IREvaluator(lower_source(src)).call("d", [1.0, 0.0])

    def test_argument_type_checked_at_call(self):
        src = "fn id(x: int): int\n return x\nend\n"
        with self.assertRaises(IRRuntimeError):
            IREvaluator(lower_source(src)).call("id", [1.5])

    def test_step_budget(self):
        src = "fn loop(n: int): int\n let i: int = 0\n while i < n\n i = i + 1\n end\n return i\nend\n"
        import can.ir.eval as ev
        old = ev.MAX_STEPS
        ev.MAX_STEPS = 200
        try:
            with self.assertRaisesRegex(IRRuntimeError, "bütçe"):
                IREvaluator(lower_source(src)).call("loop", [10 ** 6])
        finally:
            ev.MAX_STEPS = old


class PhiVerifierTests(unittest.TestCase):
    def test_phi_must_match_predecessors(self):
        module = lower_source(PROGRAMS["topla"][0])
        phi = next(i for b in module.functions[0].blocks for i in b.instructions if i.opcode == "phi")
        # drop one incoming pair: the phi no longer covers every predecessor
        phi.operands = phi.operands[:3]
        with self.assertRaisesRegex(IRValidationError, "öncül"):
            validate_module(module)

    def test_phi_type_must_match_value(self):
        module = lower_source(PROGRAMS["topla"][0])
        phi = next(i for b in module.functions[0].blocks for i in b.instructions if i.opcode == "phi")
        from can.ir.core import CANType, TypeKind, TypeOperand
        phi.operands[0] = TypeOperand(CANType(TypeKind.BOOL))
        with self.assertRaises(IRValidationError):
            validate_module(module)


if __name__ == "__main__":
    unittest.main()
