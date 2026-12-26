"""Maps, `sözlük[K, V]` (0.81.0, decision 0023): every engine agrees, including on the traps."""
import unittest

from can.bytecode import compile_module
from can.bytecode_format import BytecodeFormatError, decode, encode
from can.errors import CANError
from can.ir import dumps, loads
from can.ir.core import (CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, IRValidationError, Literal,
                         TypeKind, TypeOperand, VarRef)
from can.ir.validate import validate_module
from can.lower import LowerError

from test_fixed_ints import engines, interp, module_of

INT = CANType(TypeKind.INT, "", 64, True)
TEXT = CANType(TypeKind.STRING)
FLOAT = CANType(TypeKind.FLOAT, "", 64, True)
MAP = CANType(TypeKind.MAP, element=INT, key=TEXT)
HEAD = "kayıt Nokta\n    x: tam\n    y: tam\nson\n"


class MapBehaviourTests(unittest.TestCase):
    def same(self, src, expected):
        for name, run in engines(src):
            self.assertEqual(run(), expected, name)

    def traps(self, src, text):
        for name, run in engines(src):
            with self.assertRaises(CANError, msg=name) as caught:
                run()
            self.assertIn(text, str(caught.exception), name)

    def test_basic_operations(self):
        self.same('değişken d: sözlük[metin, tam] = {"a": 1, "b": 2}\nyazdır(d)\nyazdır(d["b"])\nd["c"] = 3\n'
                  'yazdır(uzunluk(d))\nyazdır(anahtar_var(d, "c"))\nyazdır(anahtar_var(d, "z"))\n'
                  'yazdır(anahtarlar(d))\nyazdır(değerler(d))\nd = anahtar_sil(d, "a")\nyazdır(d)\n'
                  'yazdır(anahtar_sil(d, "yok") == d)\nyazdır(tür(d))\n',
                  ["{'a': 1, 'b': 2}", "2", "3", "True", "False", "['a', 'b', 'c']", "[1, 2, 3]",
                   "{'b': 2, 'c': 3}", "True", "map"])

    def test_english_names(self):
        self.same('değişken d: map[text, int] = {"a": 1}\nyazdır(has_key(d, "a"))\nyazdır(map_keys(d))\n'
                  'yazdır(map_values(d))\nyazdır(remove_key(d, "a"))\n', ["True", "['a']", "[1]", "{}"])

    def test_int_keys_and_overwrite(self):
        self.same("değişken d: sözlük[tam, metin] = {1: \"bir\"}\nd[2] = \"iki\"\nd[1] = \"BİR\"\nyazdır(d)\n",
                  ["{1: 'BİR', 2: 'iki'}"])

    def test_empty_map_takes_its_type_from_the_context(self):
        self.same('değişken d: sözlük[metin, tam] = {}\nyazdır(uzunluk(d))\nd["x"] = 1\nyazdır(d)\n'
                  'fonksiyon boşalt(): sözlük[tam, tam]\n    döndür {}\nson\nyazdır(boşalt())\n'
                  'fonksiyon say(d: sözlük[metin, tam]): tam\n    döndür uzunluk(d)\nson\nyazdır(say({}))\n',
                  ["0", "{'x': 1}", "{}", "0"])

    def test_an_untyped_empty_map_is_refused_by_lowering(self):
        with self.assertRaises(LowerError):
            module_of("değişken d = {}\n")

    def test_missing_key_and_repeated_key_trap(self):
        self.traps('değişken d: sözlük[metin, tam] = {"a": 1}\nyazdır(d["b"])\n', "anahtar yok")
        self.traps('değişken d: sözlük[metin, tam] = {"a": 1, "a": 2}\n', "yinelenen anahtar")

    def test_maps_are_values(self):
        self.same('değişken a: sözlük[metin, tam] = {"x": 1}\ndeğişken b = a\nb["x"] = 9\nyazdır(a)\nyazdır(b)\n'
                  'yazdır({"x": 1, "y": 2} == {"y": 2, "x": 1})\nyazdır(a == b)\n',
                  ["{'x': 1}", "{'x': 9}", "True", "False"])

    def test_values_may_be_lists_records_and_maps(self):
        self.same(HEAD + 'değişken g: sözlük[metin, liste[tam]] = {"a": [1, 2]}\nyazdır(g["a"][1])\n'
                  'değişken r: sözlük[tam, Nokta] = {1: Nokta(1, 2)}\nyazdır(r[1].y)\nyazdır(r)\n'
                  'değişken n: sözlük[metin, sözlük[metin, tam]] = {"i": {"j": 5}}\nyazdır(n["i"]["j"])\n'
                  'değişken l: liste[sözlük[metin, tam]] = [{"a": 1}, {"b": 2}]\nyazdır(l[1]["b"])\nyazdır(l)\n',
                  ["2", "2", "{1: Nokta(x: 1, y: 2)}", "5", "2", "[{'a': 1}, {'b': 2}]"])

    def test_records_may_hold_maps(self):
        self.same('kayıt Çanta\n    ad: metin\n    eşya: sözlük[metin, tam]\nson\n'
                  'değişken ç = Çanta("o", {"elma": 3})\nyazdır(ç)\nyazdır(ç.eşya["elma"])\n',
                  ["Çanta(ad: 'o', eşya: {'elma': 3})", "3"])

    def test_functions_take_and_return_maps(self):
        self.same('fonksiyon artır(d: sözlük[metin, tam], k: metin): sözlük[metin, tam]\n    değişken y = d\n'
                  '    y[k] = y[k] + 1\n    döndür y\nson\ndeğişken s: sözlük[metin, tam] = {"a": 1}\n'
                  'yazdır(artır(s, "a"))\nyazdır(s)\n', ["{'a': 2}", "{'a': 1}"])

    def test_word_count_program(self):
        self.same('fonksiyon say(kelimeler: liste[metin]): sözlük[metin, tam]\n'
                  '    değişken sayım: sözlük[metin, tam] = {}\n    for k in kelimeler\n'
                  '        eğer anahtar_var(sayım, k)\n            sayım[k] = sayım[k] + 1\n'
                  '        değilse\n            sayım[k] = 1\n        son\n    son\n    döndür sayım\nson\n'
                  'yazdır(say(["a", "b", "a"]))\n', ["{'a': 2, 'b': 1}"])

    def test_refusals(self):
        for src in ('değişken d: sözlük[metin, tam] = {1: 2}\n',
                    'değişken d: sözlük[metin, tam] = {"a": "b"}\n',
                    'değişken d = {"a": 1, "b": "x"}\n',
                    'değişken d = {1: 1, "b": 2}\n',
                    'değişken d = {1.5: 1}\n',
                    'değişken d = {doğru: 1}\n',
                    'değişken d: sözlük[ondalık, tam] = {}\n',
                    'değişken d: sözlük[tam] = {}\n',
                    'değişken d: sözlük[metin, sonuç[tam]] = {}\n',
                    'değişken d = {"a": tamam(1)}\n',
                    'değişken d = {"a": 1}\nyazdır(d[1])\n',
                    'değişken d = {"a": 1}\nd[1] = 2\n',
                    'değişken d = {"a": 1}\nd["a"] = "x"\n',
                    'değişken d = {"a": 1}\nyazdır(anahtar_var(d, 1))\n',
                    'yazdır(anahtar_var([1], 1))\n',
                    'değişken d = {"a": 1}\nyazdır(d < d)\n',
                    'değişken d = {"a": 1}\nyazdır(d + d)\n'):
            with self.subTest(src=src):
                with self.assertRaises(CANError):
                    interp(src)
                with self.assertRaises(CANError):
                    module_of(src)


def _bad(*instructions):
    block = CANBasicBlock("entry", list(instructions) + [CANInstruction("return", [Literal(INT, 0)])])
    with_error = CANModule("m", functions=[CANFunction("main", [], INT, [block])])
    return with_error


class MapIRTests(unittest.TestCase):
    def rejected(self, *instructions):
        with self.assertRaises(IRValidationError):
            validate_module(_bad(*instructions))

    def test_validator(self):
        make = CANInstruction("map_make", [TypeOperand(MAP), Literal(TEXT, "a"), Literal(INT, 1)], "m")
        validate_module(_bad(make))
        self.rejected(CANInstruction("map_make", [TypeOperand(MAP), Literal(TEXT, "a")], "m"))  # odd entries
        self.rejected(CANInstruction("map_make", [TypeOperand(MAP), Literal(INT, 1), Literal(INT, 1)], "m"))  # key type
        self.rejected(CANInstruction("map_make", [TypeOperand(MAP), Literal(TEXT, "a"), Literal(TEXT, "b")], "m"))
        self.rejected(make, CANInstruction("map_get", [VarRef("m"), Literal(INT, 1)], "v"))
        self.rejected(make, CANInstruction("map_set", [VarRef("m"), Literal(TEXT, "a"), Literal(TEXT, "x")], "v"))
        self.rejected(CANInstruction("map_get", [Literal(INT, 1), Literal(INT, 1)], "v"))
        bad_key = CANType(TypeKind.MAP, element=INT, key=FLOAT)
        self.rejected(CANInstruction("map_make", [TypeOperand(bad_key)], "m"))
        self.rejected(CANInstruction("map_make", [TypeOperand(CANType(TypeKind.MAP, element=INT))], "m"))

    def test_serialization_round_trips_keep_the_key_type(self):
        module = module_of('değişken d: sözlük[metin, liste[tam]] = {"a": [1]}\nyazdır(d)\n')
        self.assertEqual(loads(dumps(module)), module)
        decoded = decode(encode(compile_module(module)))
        self.assertIsNotNone(decoded)

    def test_the_bytecode_verifier_checks_map_construction(self):
        module = module_of('değişken d: sözlük[metin, tam] = {"a": 1}\nyazdır(d)\n')
        for mutate in (lambda ins: ("MKMAP", ins[1], ins[2] + 1), lambda ins: ("MKMAP", CANType(TypeKind.BOOL), ins[2]),
                       lambda ins: ("MKMAP", CANType(TypeKind.MAP, element=INT), ins[2])):
            compiled = compile_module(module)
            for fn in compiled.functions:
                for index, ins in enumerate(fn.code):
                    if ins[0] == "MKMAP":
                        fn.code[index] = mutate(ins)
                        break
            with self.assertRaises(BytecodeFormatError):
                decode(encode(compiled))


if __name__ == "__main__":
    unittest.main()
