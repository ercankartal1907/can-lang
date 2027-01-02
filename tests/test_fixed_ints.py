"""Fixed-width integers (0.79.0, decision 0021): every engine agrees, including on the traps."""
import os
import random
import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import BytecodeFormatError, decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator, dumps, loads
from can.ir.core import (
    CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, IRValidationError, Literal, TypeKind,
    TypeOperand, VarRef, int_range,
)
from can.ir.eval import bit_op, int_cast
from can.ir.validate import validate_module
from can.lower import TOPLEVEL, LowerError, lower_statements
from can.runtime import Interpreter

U8 = CANType(TypeKind.INT, "", 8, False)
I8 = CANType(TypeKind.INT, "", 8, True)
U32 = CANType(TypeKind.INT, "", 32, False)
I64 = CANType(TypeKind.INT, "", 64, True)
FACTOR = int(os.environ.get("CAN_FUZZ_FACTOR", "1"))


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def module_of(src):
    return lower_statements(load_program(src))


def run_vm(machine):
    machine.call(TOPLEVEL, [])
    return machine.printed


def engines(src):
    """Each engine as (name, callable returning the printed lines)."""
    module = module_of(src)

    def ev(m):
        e = IREvaluator(m, granted={"console.write"})
        e.call(TOPLEVEL, [])
        return e.printed

    return [
        ("interpreter", lambda: interp(src)),
        ("VM", lambda: run_vm(VM(compile_module(module), granted={"console.write"}))),
        ("IR evaluator", lambda: ev(module)),
        ("VM from binary bytecode", lambda: run_vm(VM(decode(encode(compile_module(module))), granted={"console.write"}))),
        ("IR after JSON", lambda: ev(loads(dumps(module)))),
    ]


class FixedIntTests(unittest.TestCase):
    def same(self, src, expected):
        for name, run in engines(src):
            self.assertEqual(run(), expected, name)

    def traps(self, src, text="taşması"):
        for name, run in engines(src):
            with self.assertRaises(CANError, msg=name) as caught:
                run()
            self.assertIn(text, str(caught.exception), name)

    def test_arithmetic_within_range(self):
        self.same("değişken a: u8 = u8(200)\nyazdır(a + u8(55))\nyazdır(a - u8(200))\nyazdır(u8(15) * u8(17))\n"
                  "yazdır(a % u8(7))\n", ["255", "0", "255", "4"])

    def test_overflow_traps_on_every_engine(self):
        self.traps("yazdır(u8(200) + u8(56))\n", "u8")
        self.traps("yazdır(u8(1) - u8(2))\n", "u8")
        self.traps("yazdır(u8(16) * u8(16))\n", "u8")
        self.traps("yazdır(i8(100) + i8(28))\n", "i8")
        self.traps("yazdır(-i8(-128))\n", "i8")
        self.traps("yazdır(u32(4000000000) * u32(2))\n")

    def test_cast_checks_range_both_ways(self):
        self.same("yazdır(u8(255))\nyazdır(i8(-128))\nyazdır(u32(4294967295))\nyazdır(i32(-2147483648))\n"
                  "yazdır(u8(u32(7)))\n", ["255", "-128", "4294967295", "-2147483648", "7"])
        self.traps("yazdır(u8(256))\n", "u8")
        self.traps("yazdır(u8(-1))\n", "u8")
        self.traps("yazdır(i8(128))\n", "i8")
        self.traps("yazdır(u32(4294967296))\n", "u32")

    def test_widening_and_type_name(self):
        self.same("değişken b: u8 = u8(250)\nyazdır(tam_sayı(b) + 10)\nyazdır(tür(b))\nyazdır(tür(i32(1)))\n"
                  "yazdır(tür(tam_sayı(b)))\nyazdır(ondalık_sayı(b))\n", ["260", "u8", "i32", "int", "250.0"])

    def test_comparisons_and_equality(self):
        self.same("yazdır(u8(3) < u8(4))\nyazdır(u8(3) == u8(3))\nyazdır(i8(-1) < i8(0))\nyazdır(u8(3) != u8(4))\n",
                  ["True", "True", "True", "True"])

    def test_bit_functions(self):
        self.same("değişken a: u8 = u8(200)\nyazdır(bit_ve(a, u8(15)))\nyazdır(bit_veya(a, u8(7)))\n"
                  "yazdır(bit_özel(a, u8(255)))\nyazdır(bit_değil(a))\nyazdır(sola_kaydır(a, 1))\n"
                  "yazdır(sağa_kaydır(a, 3))\nyazdır(bit_and(a, u8(8)))\nyazdır(shift_right(a, 7))\n",
                  ["8", "207", "55", "55", "144", "25", "8", "1"])

    def test_signed_bit_behaviour(self):
        self.same("yazdır(bit_değil(i8(5)))\nyazdır(sağa_kaydır(i8(-8), 1))\nyazdır(sola_kaydır(i8(64), 1))\n"
                  "yazdır(bit_değil(7))\nyazdır(sola_kaydır(1, 62))\n",
                  ["-6", "-4", "-128", "-8", "4611686018427387904"])

    def test_shift_amount_is_checked(self):
        self.traps("yazdır(sola_kaydır(u8(1), 8))\n", "Kaydırma")
        self.traps("yazdır(sağa_kaydır(u8(1), -1))\n", "Kaydırma")
        self.traps("yazdır(sola_kaydır(1, 64))\n", "Kaydırma")

    def test_lists_records_and_results_hold_fixed_ints(self):
        self.same("değişken bayt: liste[u8] = [u8(72), u8(105)]\nyazdır(bayt)\nyazdır(bayt[1] + u8(1))\n"
                  "kayıt Başlık\n    sürüm: u8\n    uzunluk: u32\nson\n"
                  "değişken h = Başlık(u8(2), u32(65536))\nyazdır(h)\nyazdır(h.uzunluk + u32(1))\n"
                  "fonksiyon küçült(x: tam): sonuç[u8]\n    eğer x > 255\n        döndür hata(\"büyük\")\n    son\n"
                  "    döndür tamam(u8(x))\nson\nyazdır(küçült(7))\nyazdır(küçült(300))\n",
                  ["[72, 105]", "106", "Başlık(sürüm: 2, uzunluk: 65536)", "65537", "tamam(7)", "hata('büyük')"])

    def test_functions_take_and_return_fixed_ints(self):
        self.same("fonksiyon ekle(a: u8, b: u8): u8\n    döndür a + b\nson\nyazdır(ekle(u8(1), u8(2)))\n", ["3"])
        self.traps("fonksiyon ekle(a: u8, b: u8): u8\n    döndür a + b\nson\nyazdır(ekle(u8(255), u8(1)))\n")

    def test_no_implicit_conversion(self):
        for src in ("yazdır(u8(1) + 1)\n", "yazdır(u8(1) + u16(1))\n", "yazdır(u8(1) == 1)\n",
                    "değişken x: tam = u8(1)\n", "değişken x: u8 = 5\n", "yazdır(u8(1) / u8(1))\n",
                    "yazdır(-u8(1))\n", "yazdır(bit_ve(u8(1), u16(1)))\n", "yazdır(bit_ve(1, u8(1)))\n",
                    "yazdır(sola_kaydır(u8(1), u8(1)))\n", "yazdır(u8(1.5))\n", "yazdır(u8(doğru))\n",
                    "yazdır(bit_değil(1.5))\n", "değişken l: liste[u8] = [1, 2]\n"):
            with self.subTest(src=src):
                with self.assertRaises(CANError):
                    interp(src)
                with self.assertRaises(LowerError):
                    module_of(src)

    def test_list_index_must_be_plain_int(self):
        src = "değişken l = [1, 2, 3]\nyazdır(l[u8(1)])\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            module_of(src)

    def test_a_record_field_of_a_wrong_width_is_refused(self):
        with self.assertRaises(CANError):
            interp("kayıt P\n    a: u8\nson\nyazdır(P(u16(1)))\n")
        with self.assertRaises(LowerError):
            module_of("kayıt P\n    a: u8\nson\nyazdır(P(u16(1)))\n")


def _module(instructions, ret_type=I64, extra=()):
    block = CANBasicBlock("entry", list(instructions))
    return CANModule("m", functions=[CANFunction("main", [], ret_type, [block])])


class IRValidationTests(unittest.TestCase):
    def check_bad(self, instructions):
        with self.assertRaises(IRValidationError):
            validate_module(_module(instructions))

    def test_int_cast_needs_integer_types(self):
        self.check_bad([
            CANInstruction("const", [Literal(CANType(TypeKind.FLOAT, "", 64, True), 1.0)], "f"),
            CANInstruction("int_cast", [TypeOperand(U8), VarRef("f")], "x"),
            CANInstruction("return", [Literal(I64, 0)])])
        self.check_bad([
            CANInstruction("const", [Literal(I64, 1)], "a"),
            CANInstruction("int_cast", [TypeOperand(CANType(TypeKind.BOOL)), VarRef("a")], "x"),
            CANInstruction("return", [Literal(I64, 0)])])

    def test_bit_ops_need_matching_types(self):
        self.check_bad([
            CANInstruction("const", [Literal(U8, 1)], "a"),
            CANInstruction("const", [Literal(U32, 1)], "b"),
            CANInstruction("bit_and", [TypeOperand(U8), VarRef("a"), VarRef("b")], "x"),
            CANInstruction("return", [Literal(I64, 0)])])
        self.check_bad([  # the shift amount must be a 64-bit int
            CANInstruction("const", [Literal(U8, 1)], "a"),
            CANInstruction("bit_shl", [TypeOperand(U8), VarRef("a"), VarRef("a")], "x"),
            CANInstruction("return", [Literal(I64, 0)])])
        self.check_bad([  # wrong operand count
            CANInstruction("const", [Literal(U8, 1)], "a"),
            CANInstruction("bit_not", [TypeOperand(U8), VarRef("a"), VarRef("a")], "x"),
            CANInstruction("return", [Literal(I64, 0)])])

    def test_a_literal_must_fit_its_width(self):
        self.check_bad([CANInstruction("const", [Literal(U8, 256)], "a"), CANInstruction("return", [Literal(I64, 0)])])


class BytecodeFormatTests(unittest.TestCase):
    def test_the_verifier_rejects_bad_cast_and_bit_instructions(self):
        module = module_of("yazdır(u8(1))\nyazdır(bit_değil(u8(1)))\n")
        data = bytearray(encode(compile_module(module)))
        self.assertIsNotNone(decode(bytes(data)))
        compiled = compile_module(module)
        for fn in compiled.functions:
            for index, ins in enumerate(fn.code):
                if ins[0] == "ICAST":
                    fn.code[index] = ("ICAST", CANType(TypeKind.BOOL))
                    break
        with self.assertRaises(BytecodeFormatError):
            decode(encode(compiled))
        compiled = compile_module(module)
        for fn in compiled.functions:
            for index, ins in enumerate(fn.code):
                if ins[0] == "BIT":
                    fn.code[index] = ("BIT", "bit_nope", ins[2])
                    break
        with self.assertRaises(BytecodeFormatError):
            decode(encode(compiled))


class SharedRoutineTests(unittest.TestCase):
    def test_int_cast_edges(self):
        for ctype in (U8, I8, U32, I64):
            low, high = int_range(ctype)
            self.assertEqual(int_cast(low, ctype), low)
            self.assertEqual(int_cast(high, ctype), high)
            with self.assertRaises(CANError):
                int_cast(low - 1, ctype)
            with self.assertRaises(CANError):
                int_cast(high + 1, ctype)

    def test_bit_op_stays_in_range(self):
        for ctype in (U8, I8, U32, I64):
            low, high = int_range(ctype)
            rng = random.Random(7)
            for _ in range(300 * FACTOR):
                a, b = rng.randint(low, high), rng.randint(low, high)
                n = rng.randrange(ctype.bits)
                for op, args in (("bit_and", (a, b)), ("bit_or", (a, b)), ("bit_xor", (a, b)), ("bit_not", (a,)),
                                 ("bit_shl", (a, n)), ("bit_shr", (a, n))):
                    result = bit_op(op, ctype, *args)
                    self.assertTrue(low <= result <= high, (ctype, op, args, result))


class AgreementFuzz(unittest.TestCase):
    """Random fixed-width arithmetic: the interpreter, the VM and the IR evaluator agree with each other
    and with a plain-Python model, including on which operations trap."""

    TYPES = {"u8": U8, "i8": I8, "u32": U32}

    def test_random_programs(self):
        rng = random.Random(2026)
        for _ in range(60 * FACTOR):
            name = rng.choice(list(self.TYPES))
            low, high = int_range(self.TYPES[name])
            a, b = rng.randint(low, high), rng.randint(low, high)
            op = rng.choice(["+", "-", "*"])
            src = f"yazdır({name}({a}) {op} {name}({b}))\n"
            expected = {"+": a + b, "-": a - b, "*": a * b}[op]
            fits = low <= expected <= high
            for engine, run in engines(src):
                if fits:
                    self.assertEqual(run(), [str(expected)], (engine, src))
                else:
                    with self.assertRaises(CANError, msg=(engine, src)):
                        run()


if __name__ == "__main__":
    unittest.main()
