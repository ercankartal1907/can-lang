"""Built-in functions: lowering and the shared table must agree for every name,
arity and argument type (0.21.0)."""
import itertools
import unittest

from can.lower import LowerError, lower_source
from can.rules import BUILTINS, BOOL, FLOAT, INT, TEXT, TEXT_LIST, RuleError, builtin_type

ARG_TYPES = {"tam": INT, "ondalık": FLOAT, "mantıksal": BOOL, "metin": TEXT, "liste[tam]": None}
NAMES = {INT: "tam", FLOAT: "ondalık", BOOL: "mantıksal", TEXT: "metin"}


def type_name(ctype):
    if ctype.kind.value == "array":
        return f"liste[{NAMES[ctype.element]}]"
    if ctype not in NAMES and ctype.kind.value == "int":
        from can.ir.core import int_type_name
        return int_type_name(ctype)
    return NAMES[ctype]


def arg_list(count):
    params = [f"a{i}" for i in range(count)]
    return params


class BuiltinRuleSweep(unittest.TestCase):
    def test_lowering_agrees_with_the_table(self):
        list_type_name = "liste[tam]"
        from can.ir.core import CANType, TypeKind
        list_ctype = CANType(TypeKind.ARRAY, element=INT)
        pool = [("tam", INT), ("ondalık", FLOAT), ("mantıksal", BOOL), ("metin", TEXT), (list_type_name, list_ctype)]
        for name in sorted(BUILTINS):
            for count in (0, 1, 2):
                for combo in itertools.product(pool, repeat=count):
                    arg_types = [t for _, t in combo]
                    try:
                        result = builtin_type(name, arg_types)
                    except RuleError:
                        result = None
                    params = ", ".join(f"a{i}: {n}" for i, (n, _) in enumerate(combo))
                    args = ", ".join(f"a{i}" for i in range(count))
                    with self.subTest(name=name, args=[n for n, _ in combo]):
                        if result is None or result.kind.value == "void":   # 0.92.0: a call that gives no value cannot be returned
                            with self.assertRaises(LowerError):
                                lower_source(f"fn f({params}): tam\n return {name}({args})\nend\n")
                        else:
                            declared = type_name(result)
                            lower_source(f"fn f({params}): {declared}\n return {name}({args})\nend\n")

    def test_arity_and_kind_messages(self):
        with self.assertRaisesRegex(RuleError, "1 argüman"):
            builtin_type("metin_yap", [])
        with self.assertRaisesRegex(RuleError, "0 veya 1"):
            builtin_type("dizin_listele", [TEXT, TEXT])
        with self.assertRaisesRegex(RuleError, "metin olmalı"):
            builtin_type("dosya_oku", [INT])

    def test_aliases_share_one_definition(self):
        self.assertIs(BUILTINS["len"], BUILTINS["uzunluk"])
        self.assertIs(BUILTINS["write_text"], BUILTINS["dosya_yaz"])


if __name__ == "__main__":
    unittest.main()
