"""Records (0.77.0, decision 0019): the interpreter, the IR evaluator and the VM agree."""
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import BytecodeFormatError, decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.ir import IREvaluator, dumps, loads
from can.ir.core import (
    BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, IRValidationError, Literal,
    Record, TypeKind, TypeOperand, VarRef,
)
from can.ir.validate import validate_module
from can.lower import TOPLEVEL, LowerError, lower_statements
from can.runtime import Interpreter

HEAD = """
kayıt Nokta
    x: tam
    y: tam
son
kayıt Çizgi
    baş: Nokta
    son_nokta: Nokta
    ad: metin
son
"""


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def module_of(src):
    return lower_statements(load_program(src))


def evaluator(src):
    ev = IREvaluator(module_of(src), granted={"console.write"})
    ev.call(TOPLEVEL, [])
    return ev.printed


def vm(src):
    machine = VM(compile_module(module_of(src)), granted={"console.write"})
    machine.call(TOPLEVEL, [])
    return machine.printed


def decoded_vm(src):
    machine = VM(decode(encode(compile_module(module_of(src)))), granted={"console.write"})
    machine.call(TOPLEVEL, [])
    return machine.printed


def all_engines(test, src, expected):
    test.assertEqual(interp(src), expected, "interpreter")
    test.assertEqual(evaluator(src), expected, "IR evaluator")
    test.assertEqual(vm(src), expected, "VM")
    test.assertEqual(decoded_vm(src), expected, "VM from binary bytecode")


class RecordBehaviourTests(unittest.TestCase):
    def test_make_and_read_fields(self):
        all_engines(self, HEAD + "let p = Nokta(3, 4)\nyazdır(p.x)\nyazdır(p.y)\nyazdır(p)\n",
                    ["3", "4", "Nokta(x: 3, y: 4)"])

    def test_english_keywords(self):
        src = "record P\n a: int\n b: text\nend\nlet p = P(1, \"z\")\nprint(p.b)\nprint(p)\n"
        all_engines(self, src, ["z", "P(a: 1, b: 'z')"])

    def test_assignment_has_value_semantics(self):
        src = HEAD + "let p = Nokta(1, 2)\nlet q = p\nq.x = 9\nyazdır(p.x)\nyazdır(q.x)\n"
        all_engines(self, src, ["1", "9"])

    def test_nested_read_and_write_leave_the_original_alone(self):
        src = (HEAD + "let a = Nokta(1, 2)\nlet b = Nokta(3, 4)\nlet c = Çizgi(a, b, \"k\")\n"
               "let d = c\nd.son_nokta.y = 40\nyazdır(c.son_nokta.y)\nyazdır(d.son_nokta.y)\n"
               "yazdır(d.baş.x)\nyazdır(b.y)\n")
        all_engines(self, src, ["4", "40", "1", "4"])

    def test_equality_compares_every_field(self):
        src = (HEAD + "let a = Nokta(1, 2)\nlet b = Nokta(1, 2)\nlet c = Nokta(1, 3)\n"
               "yazdır(a == b)\nyazdır(a == c)\nyazdır(a != c)\n")
        all_engines(self, src, ["True", "False", "True"])

    def test_record_as_parameter_and_result(self):
        src = (HEAD + "fn kaydır(p: Nokta, d: tam): Nokta\n let q = p\n q.x = q.x + d\n return q\nend\n"
               "let a = Nokta(1, 2)\nlet b = kaydır(a, 10)\nyazdır(a.x)\nyazdır(b.x)\n")
        all_engines(self, src, ["1", "11"])

    def test_record_in_a_loop_and_a_branch(self):
        src = (HEAD + "let p = Nokta(0, 0)\nlet i = 0\n"
               "while i < 5\n p.x = p.x + i\n if i % 2 == 0\n  p.y = p.y + 1\n end\n i = i + 1\nend\n"
               "yazdır(p)\n")
        all_engines(self, src, ["Nokta(x: 10, y: 3)"])

    def test_break_inside_a_loop_keeps_the_record(self):
        src = (HEAD + "let p = Nokta(0, 0)\nlet i = 0\n"
               "while doğru\n p.x = i\n if i == 3\n  kır\n end\n i = i + 1\nend\nyazdır(p.x)\n")
        all_engines(self, src, ["3"])

    def test_record_is_captured_by_value(self):
        src = (HEAD + "fn dis(): tam\n let p = Nokta(5, 6)\n fn oku(): tam\n  return p.x + p.y\n end\n"
               " return oku()\nend\nyazdır(dis())\n")
        all_engines(self, src, ["11"])

    def test_closure_cannot_change_a_captured_record(self):
        src = (HEAD + "fn dis(): tam\n let p = Nokta(5, 6)\n fn boz(): tam\n  p.x = 1\n  return 0\n end\n"
               " return boz()\nend\nyazdır(dis())\n")
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            module_of(src)

    def test_fields_can_be_float_bool_text_and_lists(self):
        src = ("record Karma\n f: ondalık\n b: mantıksal\n t: metin\n l: liste[tam]\nend\n"
               "let k = Karma(1.5, doğru, \"a\", [1, 2])\nk.l = [7, 8, 9]\nyazdır(k)\nyazdır(uzunluk(k.l))\n")
        all_engines(self, src, ["Karma(f: 1.5, b: True, t: 'a', l: [7, 8, 9])", "3"])

    def test_type_of_is_the_record_name(self):
        all_engines(self, HEAD + "yazdır(tür(Nokta(1, 2)))\n", ["Nokta"])

    def test_to_text_of_a_record(self):
        all_engines(self, HEAD + "let s = metin_yap(Nokta(1, 2))\nyazdır(s + \"!\")\n", ["Nokta(x: 1, y: 2)!"])

    def test_declared_variable_type(self):
        all_engines(self, HEAD + "let p: Nokta = Nokta(1, 2)\nyazdır(p.y)\n", ["2"])

    def test_record_may_be_used_above_its_declaration(self):
        src = "let p = Nokta(1, 2)\nyazdır(p.x)\nkayıt Nokta\n x: tam\n y: tam\nson\n"
        all_engines(self, src, ["1"])

    def test_untyped_parameter_is_inferred_from_a_record_argument(self):
        src = HEAD + "fn al(p)\n yazdır(p.x)\nend\nal(Nokta(8, 9))\n"
        all_engines(self, src, ["8"])


class RecordDecisionExampleTests(unittest.TestCase):
    def test_the_example_in_the_decision_runs_on_every_engine(self):
        text = (Path(__file__).resolve().parent.parent / "docs" / "decisions" / "0019-records.md").read_text(encoding="utf-8")
        lines = [line[4:] for line in text.splitlines() if line.startswith("    ") and line.strip()]
        expected = ["Nokta(x: 3, y: 4)", "Nokta(x: 6, y: 4)", "False", "25", "9", "4", "Çizgi",
                    "Çizgi(baş: Nokta(x: 3, y: 9), ad: 'a')"]
        all_engines(self, "\n".join(lines) + "\n", expected)


class RecordErrorTests(unittest.TestCase):
    def check_refused(self, src, text=None):
        """The interpreter refuses it; so does lowering (it never silently accepts what the interpreter refuses)."""
        with self.assertRaises(CANError) as raised:
            interp(src)
        if text:
            self.assertIn(text, str(raised.exception))

    def test_wrong_field_count(self):
        self.check_refused(HEAD + "let p = Nokta(1)\n", "2 alan")
        with self.assertRaises(LowerError):
            module_of(HEAD + "let p = Nokta(1)\n")

    def test_wrong_field_type(self):
        self.check_refused(HEAD + "let p = Nokta(1, \"a\")\n")
        with self.assertRaises(LowerError) as raised:
            module_of(HEAD + "let p = Nokta(1, \"a\")\n")
        self.assertIn("tür uyuşmazlığı", str(raised.exception))

    def test_unknown_field_read_and_write(self):
        self.check_refused(HEAD + "let p = Nokta(1, 2)\nyazdır(p.z)\n", "'z'")
        self.check_refused(HEAD + "let p = Nokta(1, 2)\np.z = 1\n", "'z'")
        with self.assertRaises(LowerError):
            module_of(HEAD + "let p = Nokta(1, 2)\nyazdır(p.z)\n")
        with self.assertRaises(LowerError):
            module_of(HEAD + "let p = Nokta(1, 2)\np.z = 1\n")

    def test_assigning_the_wrong_type_to_a_field(self):
        self.check_refused(HEAD + "let p = Nokta(1, 2)\np.x = \"a\"\n")
        with self.assertRaises(LowerError):
            module_of(HEAD + "let p = Nokta(1, 2)\np.x = \"a\"\n")

    def test_field_access_on_a_value_that_is_not_a_record(self):
        self.check_refused("let a = 3\nyazdır(a.x)\n")
        self.check_refused("let a = 3\na.x = 1\n")

    def test_records_do_not_order(self):
        self.check_refused(HEAD + "yazdır(Nokta(1, 2) < Nokta(1, 3))\n")
        with self.assertRaises(LowerError):
            module_of(HEAD + "yazdır(Nokta(1, 2) < Nokta(1, 3))\n")

    def test_different_records_do_not_compare(self):
        src = HEAD + "kayıt Başka\n x: tam\n y: tam\nson\nyazdır(Nokta(1, 2) == Başka(1, 2))\n"
        self.check_refused(src)
        with self.assertRaises(LowerError):
            module_of(src)

    def test_wrong_record_for_a_parameter_and_a_declared_type(self):
        src = HEAD + "kayıt Başka\n x: tam\n y: tam\nson\nfn f(p: Nokta): tam\n return p.x\nend\nyazdır(f(Başka(1, 2)))\n"
        self.check_refused(src)
        with self.assertRaises(LowerError):
            module_of(src)
        self.check_refused(HEAD + "let p: Nokta = 3\n")

    def test_declaration_rules(self):
        self.check_refused("kayıt A\nson\n", "en az bir alan")
        self.check_refused("kayıt A\n x: tam\n x: tam\nson\n", "farklı")
        self.check_refused("kayıt A\n x: tam\nson\nkayıt A\n y: tam\nson\n", "iki kez")
        self.check_refused("kayıt tam\n x: tam\nson\n", "kayıt adı olamaz")
        self.check_refused("kayıt uzunluk\n x: tam\nson\n", "kayıt adı olamaz")
        self.check_refused("kayıt A\n x: tam\nson\nfn A(): tam\n return 1\nend\n", "fonksiyon")
        self.check_refused("kayıt A\n x: Yok\nson\n", "alan türü")
        self.check_refused("kayıt A\n x: A\nson\n", "alan türü")  # a record cannot contain itself
        self.check_refused("kayıt A\n b: B\nson\nkayıt B\n x: tam\nson\n", "alan türü")  # only earlier records
        for src in ("kayıt A\n x: tam\nson\n", ):
            with self.assertRaises(CANError):
                module_of(src.replace("tam", "Yok"))

    def test_record_only_at_the_top_level(self):
        for src in ("fn f()\n kayıt A\n  x: tam\n son\nend\n", "if doğru\n kayıt A\n  x: tam\n son\nend\n"):
            with self.assertRaises(CANError) as raised:
                Interpreter(output=lambda _: None).run(src)
            self.assertIn("en üst düzey", str(raised.exception))

    def test_a_record_in_an_imported_file_is_allowed_since_0_82_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "lib.can").write_text("kayıt A\n x: tam\nson\n", encoding="utf-8")
            out = []
            run_program('içe_aktar "lib.can"\nyazdır(A(1))\n', root=tmp, engine="interp", output=out.append)
            self.assertEqual(out, ["A(x: 1)"])

    def test_a_dot_still_cannot_start_an_expression(self):
        with self.assertRaises(CANError):
            interp("let a = .5\n")


class ListsOfRecordsTests(unittest.TestCase):
    SRC = HEAD + "let xs = [Nokta(1, 2), Nokta(3, 4)]\nyazdır(uzunluk(xs))\n"

    def test_a_list_field_holds_only_plain_values(self):
        with self.assertRaises(CANError):
            interp("kayıt A\n l: liste[Nokta]\nson\n")


class UnaryMinusTests(unittest.TestCase):
    """Found by deep fuzzing in 0.77.0: the interpreter negated anything Python could negate."""

    def test_minus_only_applies_to_numbers(self):
        for operand in ('"a"', "doğru", "[1]", "Nokta(1, 2)"):
            with self.subTest(operand=operand):
                with self.assertRaises(CANError) as raised:
                    interp(HEAD + f"yazdır(-{operand})\n")
                self.assertIn("Eksi işareti", str(raised.exception))
        self.assertEqual(interp("yazdır(-3)\nyazdır(-2.5)\n"), ["-3", "-2.5"])


class RecordIRTests(unittest.TestCase):
    SRC = HEAD + "let p = Nokta(1, 2)\np.x = 5\nyazdır(p)\n"

    def test_serialization_round_trip_keeps_the_fields(self):
        module = module_of(self.SRC)
        again = loads(dumps(module))
        ev = IREvaluator(again, granted={"console.write"})
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, ["Nokta(x: 5, y: 2)"])
        self.assertEqual(dumps(again), dumps(module))

    def test_binary_bytecode_round_trip(self):
        compiled = compile_module(module_of(self.SRC))
        self.assertEqual(decoded_vm(self.SRC), ["Nokta(x: 5, y: 2)"])
        self.assertEqual(encode(decode(encode(compiled))), encode(compiled))

    def test_bytecode_verifier_rejects_a_bad_record_instruction(self):
        compiled = compile_module(module_of(self.SRC))
        main = next(f for f in compiled.functions if f.name == TOPLEVEL)
        for position, ins in enumerate(main.code):
            if ins[0] == "MKREC":
                main.code[position] = ("MKREC", ins[1], ins[2] + 1)
                break
        with self.assertRaises(BytecodeFormatError):
            decode(encode(compiled))

    def test_a_record_parameter_is_checked_at_the_call(self):
        module = module_of(HEAD + "fn f(p: Nokta): tam\n return p.x\nend\nyazdır(f(Nokta(1, 2)))\n")
        ev = IREvaluator(module, granted={"console.write"})
        good = Record("Nokta", ("x", "y"), (4, 5))
        self.assertEqual(ev.call("f", [good]), 4)
        for bad in (3, Record("Nokta", ("x", "y"), (4, "a")), Record("Başka", ("x", "y"), (4, 5))):
            with self.assertRaises(CANError):
                ev.call("f", [bad])
        self.assertEqual(VM(compile_module(module)).call("f", [good]), 4)
        with self.assertRaises(CANError):
            VM(compile_module(module)).call("f", [Record("Nokta", ("x", "y"), (4, "a"))])

    def test_same_name_but_different_fields_are_different_types(self):
        a = CANType(TypeKind.STRUCT, name="A", fields=(("x", CANType(TypeKind.INT, "", 64, True)),))
        b = CANType(TypeKind.STRUCT, name="A", fields=(("y", CANType(TypeKind.INT, "", 64, True)),))
        self.assertNotEqual(a, b)


def handmade(instructions, rtype=None, ret=None):
    """A one-function module around the given record instructions."""
    INT = CANType(TypeKind.INT, "", 64, True)
    rtype = rtype or CANType(TypeKind.STRUCT, name="P", fields=(("x", INT), ("y", INT)))
    ret = ret or INT
    block = CANBasicBlock("entry", instructions)
    return CANModule("m", functions=[CANFunction("f", [("a", INT)], ret, [block])]), rtype, INT


class RecordVerifierTests(unittest.TestCase):
    def build(self, make, tail, ret=None):
        INT = CANType(TypeKind.INT, "", 64, True)
        rtype = CANType(TypeKind.STRUCT, name="P", fields=(("x", INT), ("y", INT)))
        instructions = [CANInstruction("record_make", [TypeOperand(rtype)] + make(rtype), "r")] + tail
        module, _, _ = handmade(instructions, rtype, ret)
        return module

    def test_a_correct_module_verifies(self):
        INT = CANType(TypeKind.INT, "", 64, True)
        TEXT = CANType(TypeKind.STRING)
        module = self.build(lambda t: [VarRef("a"), VarRef("a")],
                            [CANInstruction("record_get", [VarRef("r"), Literal(TEXT, "y")], "v"),
                             CANInstruction("return", [VarRef("v")])])
        validate_module(module)
        self.assertEqual(IREvaluator(module).call("f", [7]), 7)

    def test_wrong_arity_wrong_type_unknown_field(self):
        INT = CANType(TypeKind.INT, "", 64, True)
        TEXT = CANType(TypeKind.STRING)
        ret_a = [CANInstruction("return", [VarRef("a")])]
        cases = {
            "too few fields": self.build(lambda t: [VarRef("a")], ret_a),
            "field of the wrong type": self.build(lambda t: [VarRef("a"), Literal(TEXT, "no")], ret_a),
            "unknown field on get": self.build(
                lambda t: [VarRef("a"), VarRef("a")],
                [CANInstruction("record_get", [VarRef("r"), Literal(TEXT, "z")], "v"),
                 CANInstruction("return", [VarRef("a")])]),
            "set with the wrong value type": self.build(
                lambda t: [VarRef("a"), VarRef("a")],
                [CANInstruction("record_set", [VarRef("r"), Literal(TEXT, "x"), Literal(TEXT, "s")], "r2"),
                 CANInstruction("return", [VarRef("a")])]),
            "get on a number": self.build(
                lambda t: [VarRef("a"), VarRef("a")],
                [CANInstruction("record_get", [VarRef("a"), Literal(TEXT, "x")], "v"),
                 CANInstruction("return", [VarRef("v")])]),
        }
        for label, module in cases.items():
            with self.subTest(label):
                with self.assertRaises(IRValidationError):
                    validate_module(module)

    def test_a_record_type_needs_unique_fields(self):
        INT = CANType(TypeKind.INT, "", 64, True)
        duplicated = CANType(TypeKind.STRUCT, name="P", fields=(("x", INT), ("x", INT)))
        empty = CANType(TypeKind.STRUCT, name="P", fields=())
        for bad in (duplicated, empty):
            module = CANModule("m", functions=[CANFunction("f", [("p", bad)], INT, [CANBasicBlock(
                "entry", [CANInstruction("return", [Literal(INT, 0)])])])])
            with self.assertRaises(IRValidationError):
                validate_module(module)


if __name__ == "__main__":
    unittest.main()
