"""Lists of records and nested lists (0.80.0, decision 0022): every engine agrees."""
import unittest

from can.errors import CANError
from can.ir import dumps, loads
from can.ir.core import (CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, IRValidationError,
                         Literal, TypeKind)
from can.ir.validate import validate_module
from can.lower import LowerError

from test_fixed_ints import engines, interp, module_of

HEAD = "kayıt Nokta\n    x: tam\n    y: tam\nson\n"
INT = CANType(TypeKind.INT, "", 64, True)


class NestedListTests(unittest.TestCase):
    def same(self, src, expected):
        for name, run in engines(src):
            self.assertEqual(run(), expected, name)

    def test_list_of_records(self):
        self.same(HEAD + "değişken ps: liste[Nokta] = [Nokta(1, 2), Nokta(3, 4)]\nyazdır(ps)\nyazdır(ps[1].x)\n"
                  "yazdır(uzunluk(ps))\nps[0] = Nokta(9, 9)\nyazdır(ps[0])\n",
                  ["[Nokta(x: 1, y: 2), Nokta(x: 3, y: 4)]", "3", "2", "Nokta(x: 9, y: 9)"])

    def test_for_each_and_functions_over_records(self):
        self.same(HEAD + "fonksiyon topla(ps: liste[Nokta]): tam\n    değişken t = 0\n    for p in ps\n"
                  "        t = t + p.x + p.y\n    son\n    döndür t\nson\n"
                  "fonksiyon ikili(a: Nokta): liste[Nokta]\n    döndür [a, Nokta(a.x + 1, a.y)]\nson\n"
                  "yazdır(topla([Nokta(1, 2), Nokta(3, 4)]))\nyazdır(ikili(Nokta(0, 0)))\n",
                  ["10", "[Nokta(x: 0, y: 0), Nokta(x: 1, y: 0)]"])

    def test_value_semantics_and_equality(self):
        self.same(HEAD + "değişken a = [Nokta(1, 2)]\ndeğişken b = a\nb[0] = Nokta(5, 5)\nyazdır(a)\nyazdır(b)\n"
                  "yazdır(a == [Nokta(1, 2)])\nyazdır(a == b)\n",
                  ["[Nokta(x: 1, y: 2)]", "[Nokta(x: 5, y: 5)]", "True", "False"])

    def test_nested_lists(self):
        self.same("değişken m: liste[liste[tam]] = [[1, 2], [3]]\nyazdır(m)\nyazdır(m[0][1])\nm[1] = [7, 8, 9]\n"
                  "yazdır(m)\nyazdır(uzunluk(m[1]))\n", ["[[1, 2], [3]]", "2", "[[1, 2], [7, 8, 9]]", "3"])

    def test_three_levels_and_lists_of_lists_of_records(self):
        self.same(HEAD + "değişken c: liste[liste[liste[metin]]] = [[[\"a\"], [\"b\", \"c\"]]]\nyazdır(c[0][1][1])\n"
                  "değişken g: liste[liste[Nokta]] = [[Nokta(1, 1)], [Nokta(2, 2), Nokta(3, 3)]]\nyazdır(g[1][1].x)\n"
                  "yazdır(g)\n", ["c", "3", "[[Nokta(x: 1, y: 1)], [Nokta(x: 2, y: 2), Nokta(x: 3, y: 3)]]"])

    def test_records_with_list_fields_of_records_and_lists(self):
        self.same(HEAD + "kayıt Şekil\n    ad: metin\n    köşe: liste[Nokta]\n    ızgara: liste[liste[tam]]\nson\n"
                  "değişken s = Şekil(\"kare\", [Nokta(0, 0), Nokta(1, 1)], [[1, 2], [3, 4]])\n"
                  "yazdır(s)\nyazdır(s.köşe[1].y)\nyazdır(s.ızgara[1][0])\n",
                  ["Şekil(ad: 'kare', köşe: [Nokta(x: 0, y: 0), Nokta(x: 1, y: 1)], ızgara: [[1, 2], [3, 4]])",
                   "1", "3"])

    def test_refusals(self):
        for src in (HEAD + "değişken l: liste[Nokta] = [Nokta(1, 2), 5]\n",
                    HEAD + "değişken l: liste[Nokta] = [1]\n",
                    "değişken l: liste[liste[tam]] = [[1], [\"a\"]]\n",
                    "değişken l: liste[liste[tam]] = [1]\n",
                    "değişken l = [tamam(1)]\n",
                    "değişken l: liste[liste] = [[1]]\n",
                    "kayıt A\n    l: liste[Yok]\nson\n"):
            with self.subTest(src=src):
                with self.assertRaises(CANError):
                    interp(src)
                with self.assertRaises(CANError):
                    module_of(src)

    def test_validator_rejects_mixed_and_foreign_elements(self):
        def bad(*instructions):
            block = CANBasicBlock("entry", list(instructions) + [CANInstruction("return", [Literal(INT, 0)])])
            with self.assertRaises(IRValidationError):
                validate_module(CANModule("m", functions=[CANFunction("main", [], INT, [block])]))

        bad(CANInstruction("const", [Literal(INT, 1)], "a"),
            CANInstruction("list_make", [Literal(INT, 1)], "l1"),
            CANInstruction("list_make", [Literal(INT, 2)], "l2"),
            CANInstruction("list_make", [__import__("can.ir.core", fromlist=["VarRef"]).VarRef("l1"), Literal(INT, 3)], "bad"))
        bad(CANInstruction("list_make", [Literal(INT, 1)], "l1"),
            CANInstruction("list_set", [Literal(INT, 1), Literal(INT, 0), Literal(INT, 1)], "x"))

    def test_json_round_trip_keeps_nested_types(self):
        module = module_of(HEAD + "değişken g: liste[liste[Nokta]] = [[Nokta(1, 1)]]\nyazdır(g)\n")
        self.assertEqual(loads(dumps(module)), module)


if __name__ == "__main__":
    unittest.main()
