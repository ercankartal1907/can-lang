"""Result values (0.78.0, decision 0020): `sonuç[T]` agrees on every engine."""
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import BytecodeFormatError, decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.ir import IREvaluator, dumps, loads
from can.ir.core import (
    CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, IRValidationError, Literal, Result, TypeKind,
    TypeOperand, VarRef,
)
from can.ir.validate import validate_module
from can.lower import TOPLEVEL, LowerError, lower_statements
from can.runtime import Interpreter

INT = CANType(TypeKind.INT, "", 64, True)
TEXT = CANType(TypeKind.STRING)

DIV = """
fn böl(a: ondalık, b: ondalık): sonuç[ondalık]
    if b == 0.0
        return hata("sıfıra bölme")
    end
    return tamam(a / b)
end
"""


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def module_of(src):
    return lower_statements(load_program(src))


def run_vm(machine):
    machine.call(TOPLEVEL, [])
    return machine.printed


def all_engines(test, src, expected):
    test.assertEqual(interp(src), expected, "interpreter")
    module = module_of(src)
    test.assertEqual(run_vm(VM(compile_module(module), granted={"console.write"})), expected, "VM")
    ev = IREvaluator(module, granted={"console.write"})
    ev.call(TOPLEVEL, [])
    test.assertEqual(ev.printed, expected, "IR evaluator")
    test.assertEqual(run_vm(VM(decode(encode(compile_module(module))), granted={"console.write"})), expected,
                     "VM from binary bytecode")
    again = IREvaluator(loads(dumps(module)), granted={"console.write"})
    again.call(TOPLEVEL, [])
    test.assertEqual(again.printed, expected, "IR after a JSON round trip")


class ResultBehaviourTests(unittest.TestCase):
    def test_ok_and_error_paths(self):
        src = DIV + ("let a = böl(1.0, 4.0)\nlet b = böl(1.0, 0.0)\nprint(başarılı(a))\nprint(başarılı(b))\n"
                     "print(değer(a))\nprint(hata_metni(b))\nprint(a)\nprint(b)\n")
        all_engines(self, src, ["True", "False", "0.25", "sıfıra bölme", "tamam(0.25)", "hata('sıfıra bölme')"])

    def test_english_names(self):
        src = ("fn f(x: int): result[int]\n if x < 0\n  return err(\"negatif\")\n end\n return ok(x * 2)\nend\n"
               "print(is_ok(f(3)))\nprint(value(f(3)))\nprint(error_text(f(-1)))\n")
        all_engines(self, src, ["True", "6", "negatif"])

    def test_every_value_type(self):
        src = ("print(tamam(1))\nprint(tamam(1.5))\nprint(tamam(doğru))\nprint(tamam(\"a\"))\n")
        all_engines(self, src, ["tamam(1)", "tamam(1.5)", "tamam(True)", "tamam('a')"])

    def test_try_conversions(self):
        src = ("print(tam_dene(\"42\"))\nprint(tam_dene(\"4x\"))\nprint(ondalık_dene(\"2.5\"))\n"
               "print(ondalık_dene(\"x\"))\nprint(tam_dene(\"9223372036854775808\"))\nprint(ondalık_dene(\"inf\"))\n"
               "print(tam_dene(\"\"))\n")
        all_engines(self, src, ["tamam(42)", "hata('Tam sayıya dönüştürülemedi.')", "tamam(2.5)",
                                "hata('Ondalık sayıya dönüştürülemedi.')", "hata('Tam sayıya dönüştürülemedi.')",
                                "hata('Ondalık sayıya dönüştürülemedi.')", "hata('Tam sayıya dönüştürülemedi.')"])

    def test_the_conversion_that_stops_still_stops(self):
        with self.assertRaises(CANError):
            interp("print(tam_sayı(\"abc\"))\n")

    def test_equality(self):
        src = ("print(tamam(1) == tamam(1))\nprint(tamam(1) == tamam(2))\n"
               "print(tam_dene(\"a\") == tam_dene(\"b\"))\nprint(tamam(1) != tam_dene(\"a\"))\n")
        all_engines(self, src, ["True", "False", "True", "True"])

    def test_type_of_and_to_text(self):
        all_engines(self, "print(tür(tamam(1)))\nprint(metin_yap(tamam(2)) + \"!\")\n", ["result", "tamam(2)!"])

    def test_result_in_a_loop_a_branch_and_a_variable(self):
        src = ("let toplam = 0\nlet i = 0\nwhile i < 4\n let r = tam_dene(metin_yap(i))\n"
               " if başarılı(r)\n  toplam = toplam + değer(r)\n end\n i = i + 1\nend\nprint(toplam)\n")
        all_engines(self, src, ["6"])

    def test_hata_takes_its_type_from_a_declared_variable_an_assignment_and_an_argument(self):
        src = ("fn al(r: sonuç[tam]): metin\n if başarılı(r)\n  return \"ok\"\n end\n return hata_metni(r)\nend\n"
               "let a: sonuç[tam] = hata(\"bir\")\nprint(hata_metni(a))\n"
               "let b: sonuç[tam] = tamam(1)\nb = hata(\"iki\")\nprint(hata_metni(b))\n"
               "print(al(hata(\"üç\")))\nprint(al(tamam(1)))\n")
        all_engines(self, src, ["bir", "iki", "üç", "ok"])

    def test_a_result_inside_a_record_field_is_refused(self):
        with self.assertRaises(CANError):
            interp("kayıt R\n r: sonuç[tam]\nson\n")

    def test_a_result_can_be_a_parameter_and_be_inferred(self):
        src = "fn g(r)\n print(başarılı(r))\nend\ng(tamam(3))\ng(tam_dene(\"x\"))\n"
        all_engines(self, src, ["True", "False"])


class ResultErrorTests(unittest.TestCase):
    def refused(self, src, text=None):
        with self.assertRaises(CANError) as raised:
            interp(src)
        if text:
            self.assertIn(text, str(raised.exception))

    def test_value_of_a_failure_and_error_of_a_success_stop_the_program(self):
        self.refused("print(değer(hata_dene()))\n".replace("hata_dene()", "tam_dene(\"x\")"), "sonuç başarısız")
        self.refused("print(hata_metni(tamam(1)))\n", "hata metni yok")
        for src, text in (("print(değer(tam_dene(\"x\")))\n", "sonuç başarısız"),
                          ("print(hata_metni(tamam(1)))\n", "hata metni yok")):
            module = module_of(src)
            with self.assertRaises(CANError) as raised:
                run_vm(VM(compile_module(module), granted={"console.write"}))
            self.assertIn(text, str(raised.exception))

    def test_wrong_arguments(self):
        for src in ("print(tamam([1]))\n", "print(başarılı(3))\n", "print(değer(\"a\"))\n", "print(tam_dene(3))\n",
                    "print(hata(3))\n", "print(tamam(1, 2))\n"):
            with self.subTest(src=src):
                self.refused(src)
        for src in ("print(başarılı(3))\n", "print(değer(\"a\"))\n", "print(tam_dene(3))\n", "print(tamam(1, 2))\n",
                    "print(tamam([1]))\n"):
            with self.subTest(lowering=src):
                with self.assertRaises(LowerError):
                    module_of(src)

    def test_wrong_declared_result_type(self):
        src = "fn f(): sonuç[tam]\n return tamam(\"a\")\nend\nprint(f())\n"
        self.refused(src)
        with self.assertRaises(LowerError) as raised:
            module_of(src)
        self.assertIn("tür uyuşmazlığı", str(raised.exception))
        self.refused("let r: sonuç[tam] = tamam(1.5)\n")
        self.refused("let r: sonuç[tam] = 3\n")

    def test_results_do_not_order(self):
        self.refused("print(tamam(1) < tamam(2))\n")
        with self.assertRaises(LowerError):
            module_of("print(tamam(1) < tamam(2))\n")

    def test_different_result_types_do_not_compare(self):
        with self.assertRaises(LowerError):
            module_of("print(tamam(1) == tamam(1.5))\n")

    def test_the_names_cannot_be_records(self):
        self.refused("kayıt hata\n x: tam\nson\n", "kayıt adı olamaz")
        self.refused("kayıt sonuç\n x: tam\nson\n", "kayıt adı olamaz")

    def test_hata_without_a_type_context_runs_on_the_interpreter_only(self):
        src = "let r = hata(\"x\")\nprint(başarılı(r))\n"
        self.assertEqual(interp(src), ["False"])
        with self.assertRaises(LowerError):
            module_of(src)
        out = []
        engine = run_program(src, grants={"console.write"}, output=out.append)
        self.assertEqual((engine, out), ("interp", ["False"]))

    def test_a_list_of_results_is_refused(self):
        self.refused("let xs = [tamam(1)]\n")
        with self.assertRaises(LowerError):
            module_of("let xs = [tamam(1)]\n")


class ResultIRTests(unittest.TestCase):
    RT = CANType(TypeKind.RESULT, element=INT)

    def module(self, instructions, ret=None, params=None):
        block = CANBasicBlock("entry", instructions)
        return CANModule("m", functions=[CANFunction("f", params or [("a", INT)], ret or INT, [block])])

    def test_checked_values_at_a_call(self):
        module = module_of("fn f(r: sonuç[tam]): tam\n if başarılı(r)\n  return değer(r)\n end\n return 0\nend\n"
                           "print(f(tamam(1)))\n")
        ev = IREvaluator(module, granted={"console.write"})
        self.assertEqual(ev.call("f", [Result(True, 5)]), 5)
        self.assertEqual(ev.call("f", [Result(False, "x")]), 0)
        for bad in (5, Result(True, "s"), Result(False, 3)):
            with self.assertRaises(CANError):
                ev.call("f", [bad])

    def test_verifier_cases(self):
        good = self.module([CANInstruction("result_ok", [TypeOperand(self.RT), VarRef("a")], "r"),
                            CANInstruction("result_value", [VarRef("r")], "v"),
                            CANInstruction("return", [VarRef("v")])])
        validate_module(good)
        self.assertEqual(IREvaluator(good).call("f", [4]), 4)
        bad = {
            "ok of the wrong type": [CANInstruction("result_ok", [TypeOperand(self.RT), Literal(TEXT, "s")], "r"),
                                     CANInstruction("return", [VarRef("a")])],
            "err needs text": [CANInstruction("result_err", [TypeOperand(self.RT), VarRef("a")], "r"),
                               CANInstruction("return", [VarRef("a")])],
            "value of a number": [CANInstruction("result_value", [VarRef("a")], "v"),
                                  CANInstruction("return", [VarRef("v")])],
            "try on a number": [CANInstruction("try_int", [VarRef("a")], "v"),
                                CANInstruction("return", [VarRef("a")])],
            "not a result type": [CANInstruction("result_ok", [TypeOperand(INT), VarRef("a")], "r"),
                                  CANInstruction("return", [VarRef("a")])],
        }
        for label, instructions in bad.items():
            with self.subTest(label):
                with self.assertRaises(IRValidationError):
                    validate_module(self.module(instructions))

    def test_result_of_a_list_is_not_a_type(self):
        bad = CANType(TypeKind.RESULT, element=CANType(TypeKind.ARRAY, element=INT))
        module = self.module([CANInstruction("return", [VarRef("a")])], params=[("r", bad), ("a", INT)])
        with self.assertRaises(IRValidationError):
            validate_module(module)

    def test_bytecode_verifier_rejects_an_unknown_try(self):
        compiled = compile_module(module_of("print(tam_dene(\"1\"))\n"))
        main = next(f for f in compiled.functions if f.name == TOPLEVEL)
        main.code = [("TRY", "try_hex") if ins[0] == "TRY" else ins for ins in main.code]
        with self.assertRaises(BytecodeFormatError):
            decode(encode(compiled))


class ResultDecisionTests(unittest.TestCase):
    def test_the_example_in_the_decision_runs_on_every_engine(self):
        text = (Path(__file__).resolve().parent.parent / "docs" / "decisions" / "0020-result-values.md").read_text(encoding="utf-8")
        src = "\n".join(line[4:] for line in text.splitlines() if line.startswith("    ")) + "\n"
        all_engines(self, src, ["True", "0.25", "hata('sıfıra bölme')", "sıfıra bölme", "43",
                                "hata('Tam sayıya dönüştürülemedi.')", "True"])


if __name__ == "__main__":
    unittest.main()
